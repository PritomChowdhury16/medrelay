import numpy as np
import pandas as pd


def build_time_series_features(series: np.ndarray) -> pd.DataFrame:
    """
    Construct lag, rolling-window, and calendar features from a 1D daily
    consumption array without peeking into future observations.
    """
    values = np.asarray(series, dtype=float)
    df = pd.DataFrame({"consumption": values})
    df["day_index"] = np.arange(len(values), dtype=float)
    df["dow_sin"] = np.sin(2.0 * np.pi * (df["day_index"] % 7.0) / 7.0)
    df["dow_cos"] = np.cos(2.0 * np.pi * (df["day_index"] % 7.0) / 7.0)
    df["lag_1"] = df["consumption"].shift(1)
    df["rolling_7"] = df["consumption"].shift(1).rolling(window=7, min_periods=1).mean()
    df["rolling_14"] = df["consumption"].shift(1).rolling(window=14, min_periods=1).mean()
    return df.dropna().reset_index(drop=True)
