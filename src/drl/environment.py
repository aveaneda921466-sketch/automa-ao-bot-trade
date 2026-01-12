# src/drl/environment.py

import gymnasium as gym
import numpy as np
import pandas as pd
from gymnasium import spaces

class TradingEnv(gym.Env):
    metadata = {'render_modes': ['human']}

    def __init__(self, df, lookback_window=30, initial_balance=10000):
        super().__init__()

        if df is None or df.empty:
            raise ValueError("O DataFrame não pode ser nulo ou vazio.")

        self.df = df.select_dtypes(include=np.number).copy()
        self.lookback_window = lookback_window
        self.initial_balance = initial_balance

        self.num_features = self.df.shape[1]

        self.action_space = spaces.Box(low=-1, high=1, shape=(1,), dtype=np.float32)
        self.observation_space = spaces.Box(
            low=-np.inf, high=np.inf,
            shape=(self.lookback_window * self.num_features,), dtype=np.float32
        )

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)

        self.balance = self.initial_balance
        self.net_worth = self.initial_balance
        self.crypto_held = 0
        self.trades = []

        # Usar a API pública e correta: self.np_random
        self.current_step = self.np_random.integers(
            self.lookback_window, len(self.df) - 1
        )

        return self._next_observation(), {}

    def step(self, action):
        action_val = action[0]
        current_price = self.df['close'].iloc[self.current_step]

        if action_val > 0.5 and self.balance > 0:
            self.crypto_held = self.balance / current_price
            self.balance = 0
            self.trades.append({'type': 'buy', 'price': current_price, 'step': self.current_step})
        elif action_val < -0.5 and self.crypto_held > 0:
            self.balance = self.crypto_held * current_price
            self.crypto_held = 0
            self.trades.append({'type': 'sell', 'price': current_price, 'step': self.current_step})

        self.net_worth = self.balance + self.crypto_held * current_price
        reward = self._calculate_reward()
        self.current_step += 1

        done = self.net_worth <= 0 or self.current_step >= len(self.df) - 1
        truncated = False

        obs = self._next_observation()

        return obs, reward, done, truncated, {}

    def _next_observation(self):
        end = self.current_step + 1
        start = end - self.lookback_window
        obs = self.df.iloc[start:end].values
        return obs.flatten().astype(np.float32)

    def _calculate_reward(self):
        if len(self.trades) < 2:
            return 0
        returns = pd.Series([t['price'] for t in self.trades]).pct_change().dropna()
        if len(returns) > 1:
            sharpe_ratio = returns.mean() / (returns.std() + 1e-8)
            return sharpe_ratio if not np.isnan(sharpe_ratio) else 0
        return 0

    def render(self, mode='human'):
        profit = self.net_worth - self.initial_balance
        print(f'Step: {self.current_step}, Net Worth: {self.net_worth:.2f}, Profit: {profit:.2f}')
