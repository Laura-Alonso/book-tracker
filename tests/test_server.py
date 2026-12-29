import socket
import unittest

import server


class WaitingConnectionsTest(unittest.TestCase):
    def test_a_page_can_open_many_connections_at_once(self):
        # Nothing answers here, so every connection has to wait its turn.
        httpd = server.Server(("127.0.0.1", 0), server.Handler)
        self.addCleanup(httpd.server_close)
        for _ in range(30):
            waiting = socket.create_connection(httpd.server_address, timeout=2)
            self.addCleanup(waiting.close)


if __name__ == "__main__":
    unittest.main()
