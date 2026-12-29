"""Neural networks that forecast SOH loss from the full list of past check-ups. Compared with the main model in compare.py.

A single small network barely uses a graphics card, so many are trained at once, each on its own rows.
"""
import numpy as np
import torch
from torch import nn
from torch.func import functional_call, stack_module_state, vmap
from torch.nn.utils.rnn import pad_sequence

from pipeline import to_history

DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'
HEADS = 4


class LSTMLayer(nn.Module):
    """The usual LSTM equations. nn.LSTM cannot train many networks at once."""

    def __init__(self, size, hidden):
        super().__init__()
        self.gates = nn.Linear(size + hidden, 4 * hidden)
        nn.init.uniform_(self.gates.weight, -hidden ** -0.5, hidden ** -0.5)

    def forward(self, x):
        state = memory = x.new_zeros(len(x), self.gates.out_features // 4)
        states = []
        for step in x.unbind(1):
            keep, add, show, new = self.gates(torch.cat([step, state], dim=1)).chunk(4, dim=1)
            memory = keep.sigmoid() * memory + add.sigmoid() * new.tanh()
            state = show.sigmoid() * memory.tanh()
            states.append(state)
        return torch.stack(states, dim=1)


class TransformerLayer(nn.Module):
    def __init__(self, hidden):
        super().__init__()
        self.norm, self.norm2 = nn.LayerNorm(hidden), nn.LayerNorm(hidden)
        self.queries, self.mix = nn.Linear(hidden, 3 * hidden), nn.Linear(hidden, hidden)
        self.change = nn.Sequential(nn.Linear(hidden, 2 * hidden), nn.ReLU(), nn.Linear(2 * hidden, hidden))

    def forward(self, x):
        rows, steps, hidden = x.shape
        q, k, v = self.queries(self.norm(x)).reshape(rows, steps, 3 * HEADS, hidden // HEADS).transpose(1, 2).chunk(3, dim=1)
        # Each check-up sees only itself and earlier ones, so the padding after the last one has no effect
        later = torch.ones(steps, steps, dtype=torch.bool, device=x.device).triu(1)
        weights = (q @ k.transpose(-1, -2) / (hidden // HEADS) ** 0.5).masked_fill(later, -1e9).softmax(-1)
        x = x + self.mix((weights @ v).transpose(1, 2).reshape(rows, steps, hidden))
        return x + self.change(self.norm2(x))


class LossNetwork(nn.Module):
    def __init__(self, kind, hidden, layers, dropout):
        super().__init__()
        self.embed = nn.Linear(4, hidden) if kind == 'Transformer' else nn.Identity()  # age is an input, so no position code is needed
        self.layers = nn.ModuleList(TransformerLayer(hidden) if kind == 'Transformer' else LSTMLayer(hidden if i else 4, hidden) for i in range(layers))
        self.dropout = nn.Dropout(dropout)
        self.head = nn.Sequential(nn.Linear(hidden + 1, hidden), nn.ReLU(), nn.Linear(hidden, 1))

    def forward(self, histories, lengths, which, horizon):
        x = self.embed(histories)
        for layer in self.layers:
            x = self.dropout(layer(x))
        state = x[torch.arange(len(x), device=x.device), lengths - 1][which]
        rate = nn.functional.softplus(self.head(torch.cat([state, horizon[:, None]], dim=1)))[:, 0]
        return rate * horizon  # no loss at 0 days, and never a gain in health


def history_steps(history):
    """Return one row per check-up: days since the last one, age, total loss and loss since the last one."""
    days = history['age'].diff().fillna(0)
    lost = -history['soh'].diff().fillna(0)
    return torch.tensor(np.column_stack([days / 50, history['age'] / 200, (1 - history['soh']) * 10, lost * 20]), dtype=torch.float32)


def pair_inputs(pairs, checkups):
    """Return the known check-ups of every starting point, their number, and each pair's starting point and days ahead."""
    starts = pairs[['cell', 'checkup']].drop_duplicates()
    cells = {name: to_history(checkups[checkups['cell'] == name]) for name in starts['cell'].unique()}
    histories = [history_steps(cells[name].head(i + 1)) for name, i in starts.itertuples(index=False)]
    which = pairs.groupby(['cell', 'checkup'], sort=False).ngroup()
    return [part.to(DEVICE) for part in (pad_sequence(histories, batch_first=True), torch.tensor([len(h) for h in histories]),
                                         torch.tensor(which.to_numpy()), torch.tensor(pairs['horizon'].to_numpy() / 100, dtype=torch.float32))]


def train(data, loss, row_sets, seeds, kind, hidden, steps, decay, layers=1, dropout=0, rate=0.01):
    """Train one network on each set of rows. Return the SOH loss each network predicts for every pair.

    With dropout, the random masks also depend on which networks are trained together.
    """
    at_once = max(1800 // hidden, 1)  # fits in 4 GB
    if len(row_sets) > at_once:
        parts = [train(data, loss, row_sets[i:i + at_once], seeds[i:i + at_once], kind, hidden, steps, decay, layers, dropout, rate)
                 for i in range(0, len(row_sets), at_once)]
        return np.concatenate(parts)
    networks = []
    for seed in seeds:
        torch.manual_seed(seed)
        networks.append(LossNetwork(kind, hidden, layers, dropout).to(DEVICE))
    weights = stack_module_state(networks)[0]
    model = networks[0]
    predict = vmap(lambda w: functional_call(model, w, tuple(data)), randomness='different')
    used = torch.zeros(len(row_sets), len(loss), device=DEVICE)
    for i, rows in enumerate(row_sets):
        used[i, rows] = 1 / len(rows)
    target = torch.tensor(np.asarray(loss) * 10, dtype=torch.float32, device=DEVICE)
    optimizer = torch.optim.AdamW(weights.values(), lr=rate, weight_decay=decay)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, steps)
    for _ in range(steps):
        optimizer.zero_grad()
        ((predict(weights) - target).abs() * used).sum().backward()  # the networks share nothing, so one sum trains each on its own
        size = sum(w.grad.flatten(1).square().sum(1) for w in weights.values()).sqrt()
        for w in weights.values():
            w.grad *= (1 / (size + 1e-6)).clamp(max=1).view(-1, *[1] * (w.dim() - 1))
        optimizer.step()
        schedule.step()
    model.eval()
    with torch.no_grad():
        return predict(weights).cpu().numpy() / 10
