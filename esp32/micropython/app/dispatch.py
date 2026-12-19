"""
dispatch.py — Routes incoming ESP-NOW packets to the right handler
==================================================================
Runs on the CAR board. A table maps (sender MAC, message type) to a handler
function. Anything not in the table is dropped and counted, so a packet from
an unknown board, or a known board sending a type it may not send, can never
move the car.

Web analogy: an HTTP router that also checks who is calling.

    dispatcher.route(remote_mac, protocol.TYPE_CONTROL, on_control)
    dispatcher.route(remote_mac, "legacy", on_legacy)
    dispatcher.handle(mac, data)    # call for every received packet
"""

import protocol


class Dispatcher:
    """Holds the routing table and a counter of dropped packets."""

    def __init__(self):
        self._routes = {}
        self.dropped = 0

    def route(self, mac, msg_type, handler):
        """
        Registers a handler.

        mac:      6-byte MAC address of the allowed sender
        msg_type: a protocol.TYPE_* value, or "legacy" for the old packet
        handler:  function(fields) with the dict from protocol.unpack()
        """
        self._routes[(bytes(mac), msg_type)] = handler

    def handle(self, mac, data):
        """
        Decodes a packet and calls the matching handler.

        mac:     sender MAC from e.irecv()
        data:    raw packet bytes
        returns: True if a handler ran, False if the packet was dropped
        """
        msg = protocol.unpack(data)
        if msg is None:
            self.dropped += 1
            return False
        msg_type, fields = msg
        handler = self._routes.get((bytes(mac), msg_type))
        if handler is None:
            self.dropped += 1
            return False
        handler(fields)
        return True
