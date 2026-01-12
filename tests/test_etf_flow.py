import unittest
from unittest.mock import patch, MagicMock
import pandas as pd
import sys
import os

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.institutional.etf_flow import ETFFlowEngine
from src.utils.config import load_config

class TestETFFlowEngine(unittest.TestCase):

    def setUp(self):
        """Prepare the config for each test."""
        self.config = load_config('config.ini')
        # Set specific thresholds for predictable testing
        self.config.set('ETF', 'POSITIVE_THRESHOLD_USD_M', '100')
        self.config.set('ETF', 'NEGATIVE_THRESHOLD_USD_M', '-100')

    def _mock_response(self, json_data, status_code=200):
        """Helper function to create a mock response object."""
        mock_resp = MagicMock()
        mock_resp.status_code = status_code
        mock_resp.json.return_value = json_data
        mock_resp.raise_for_status = MagicMock()
        if status_code != 200:
            mock_resp.raise_for_status.side_effect = Exception("HTTP Error")
        return mock_resp

    @patch('requests.get')
    def test_bullish_bias(self, mock_get):
        """Test if a strong positive net flow correctly returns a BULLISH bias."""
        # Mock API response with strong positive flows. SMA of last 5 days should be > 100
        mock_flow_data = {
            "flowData": [
                {"date": "2024-01-01", "netFlow": 50},
                {"date": "2024-01-02", "netFlow": 80},
                {"date": "2024-01-03", "netFlow": 150},
                {"date": "2024-01-04", "netFlow": 120},
                {"date": "2024-01-05", "netFlow": 110}, # Avg = 102
            ]
        }
        mock_get.return_value = self._mock_response(mock_flow_data)

        etf_engine = ETFFlowEngine(self.config)
        bias = etf_engine.get_market_bias()

        self.assertEqual(bias, "BULLISH")

    @patch('requests.get')
    def test_bearish_bias(self, mock_get):
        """Test if a strong negative net flow correctly returns a BEARISH bias."""
        # Mock API response with strong negative flows. SMA of last 5 days should be < -100
        mock_flow_data = {
            "flowData": [
                {"date": "2024-01-01", "netFlow": -50},
                {"date": "2024-01-02", "netFlow": -80},
                {"date": "2024-01-03", "netFlow": -150},
                {"date": "2024-01-04", "netFlow": -120},
                {"date": "2024-01-05", "netFlow": -110}, # Avg = -102
            ]
        }
        mock_get.return_value = self._mock_response(mock_flow_data)

        etf_engine = ETFFlowEngine(self.config)
        bias = etf_engine.get_market_bias()

        self.assertEqual(bias, "BEARISH")

    @patch('requests.get')
    def test_neutral_bias(self, mock_get):
        """Test if a mixed net flow correctly returns a NEUTRAL bias."""
        # Mock API response with mixed flows. SMA should be between -100 and 100
        mock_flow_data = {
            "flowData": [
                {"date": "2024-01-01", "netFlow": -50},
                {"date": "2024-01-02", "netFlow": 80},
                {"date": "2024-01-03", "netFlow": -30},
                {"date": "2024-01-04", "netFlow": 20},
                {"date": "2024-01-05", "netFlow": 10}, # Avg = 6
            ]
        }
        mock_get.return_value = self._mock_response(mock_flow_data)

        etf_engine = ETFFlowEngine(self.config)
        bias = etf_engine.get_market_bias()

        self.assertEqual(bias, "NEUTRAL")

    @patch('requests.get')
    def test_api_error_returns_neutral(self, mock_get):
        """Test if an API error gracefully returns a NEUTRAL bias."""
        mock_get.return_value = self._mock_response({}, status_code=500)

        etf_engine = ETFFlowEngine(self.config)
        bias = etf_engine.get_market_bias()

        self.assertEqual(bias, "NEUTRAL")

if __name__ == '__main__':
    unittest.main()
