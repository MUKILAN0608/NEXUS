"""Tests for SystemInspector."""
import unittest
from utils.system import SystemInspector


class TestSystemInspector(unittest.TestCase):
    def test_parse_meminfo_structure(self):
        result = SystemInspector.parse_meminfo()
        self.assertIsInstance(result, dict)
        self.assertIn("MemTotal", result)

    def test_parse_vmstat_structure(self):
        result = SystemInspector.parse_vmstat()
        self.assertIsInstance(result, dict)

    def test_collect_process_memory_structure(self):
        result = SystemInspector.collect_process_memory(limit=5)
        self.assertIsInstance(result, list)
        if result:
            process = result[0]
            self.assertIn("pid", process)
            self.assertIn("rss", process)
            self.assertIn("vms", process)


if __name__ == "__main__":
    unittest.main()
