"""
Sortify v3.0.0 - Cloud Server Manager Test Suite
Tests background subprocess lifecycle, health check polling,
port conflict resolution, double-start concurrency protection, and graceful process shutdown.
"""

import os
import sys
import time
import socket
import unittest
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(BASE_DIR))

from core.cloud_server_manager import CloudServerManager, CloudServerState


class TestCloudServerManager(unittest.TestCase):

    def setUp(self):
        self.mgr = CloudServerManager.get_instance()
        # Ensure stopped before each test
        self.mgr.stop()

    def tearDown(self):
        # Ensure stopped after each test
        self.mgr.stop()

    def test_01_port_utilities(self):
        """Test port checking and finding open ports."""
        # Find an open port
        open_port = CloudServerManager.find_available_port(5500)
        self.assertIsInstance(open_port, int)
        self.assertGreaterEqual(open_port, 5500)

        # Bind a socket to that port
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", open_port))
            s.listen(1)
            # Port should now be in use
            self.assertTrue(CloudServerManager.is_port_in_use(open_port, "127.0.0.1"))
            # Next open port should be different
            next_open = CloudServerManager.find_available_port(open_port, "127.0.0.1")
            self.assertNotEqual(open_port, next_open)

    def test_02_server_start_readiness_and_shutdown(self):
        """Test starting the server, polling readiness, and stopping."""
        # Start on an open test port
        test_port = CloudServerManager.find_available_port(5600)
        
        ok, msg = self.mgr.start(desired_port=test_port)
        self.assertTrue(ok, f"Start failed: {msg}")

        # Wait until ready
        ready, r_msg = self.mgr.wait_until_ready(timeout=10.0)
        self.assertTrue(ready, f"Server failed to become ready: {r_msg}")
        self.assertTrue(self.mgr.is_running())
        self.assertEqual(self.mgr.state, CloudServerState.RUNNING)

        # Verify health check succeeds
        self.assertTrue(self.mgr.check_health())

        # Stop server
        self.mgr.stop()
        time.sleep(0.5)

        # Verify stopped
        self.assertEqual(self.mgr.state, CloudServerState.NOT_RUNNING)
        self.assertFalse(self.mgr.is_running())

    def test_03_double_start_protection(self):
        """Test that rapid multiple calls to start() do not spawn duplicate processes."""
        test_port = CloudServerManager.find_available_port(5700)

        # First start
        ok1, msg1 = self.mgr.start(desired_port=test_port)
        self.assertTrue(ok1)

        # Wait until ready
        ready, _ = self.mgr.wait_until_ready(timeout=10.0)
        self.assertTrue(ready)

        proc1_pid = self.mgr._process.pid if self.mgr._process else None
        self.assertIsNotNone(proc1_pid)

        # Second start attempt (should reuse existing)
        ok2, msg2 = self.mgr.start(desired_port=test_port)
        self.assertTrue(ok2)
        proc2_pid = self.mgr._process.pid if self.mgr._process else None

        # PID should remain identical
        self.assertEqual(proc1_pid, proc2_pid)

        # Clean shutdown
        self.mgr.stop()


def run_all_tests():
    suite = unittest.TestLoader().loadTestsFromTestCase(TestCloudServerManager)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
