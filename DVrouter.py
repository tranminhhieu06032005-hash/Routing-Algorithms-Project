####################################################
# DVrouter.py
# Name: Trần Minh Hiếu
# HUID: 24020131
#####################################################

import json
from router import Router

class DVrouter(Router):
    """Distance vector routing protocol implementation."""

    def __init__(self, addr, heartbeat_time):
        Router.__init__(self, addr)
        self.heartbeat_time = heartbeat_time
        self.last_time = 0

        # Bảng chuyển tiếp: {dest: (cost, port)}
        self.forwarding_table = {}
        # Vector khoảng cách của chính router này: {dest: cost}
        self.distance_vector = {}
        # Tất cả các liên kết trực tiếp: {port: (endpoint_addr, cost)}
        self.neighbors = {}
        # Lưu trữ vector khoảng cách nhận từ các ROUTER thực sự: {router_addr: {dest: cost}}
        self.neighbor_vectors = {}

        # Khởi tạo khoảng cách tới chính mình
        self.distance_vector[self.addr] = 0
        self.forwarding_table[self.addr] = (0, None)

    def send_distance_vector(self):
        """Chỉ gửi Vector khoảng cách tới các liên kết trực tiếp là Router"""
        for port in self.neighbors:
            pkt = self.create_routing_packet(self.distance_vector)
            self.send(port, pkt)

    def create_routing_packet(self, vector):
        """Tạo gói tin định tuyến"""
        from packet import Packet
        vector_str = json.dumps(vector)
        return Packet(Packet.ROUTING, self.addr, None, content=vector_str)

    def update_forwarding_table(self):
        """Tính toán bảng chuyển tiếp kết hợp chính xác giữa Bellman-Ford và các liên kết trực tiếp kết nối tới Client"""
        new_distance_vector = {self.addr: 0}
        new_forwarding_table = {self.addr: (0, None)}

        # Thu thập tất cả các đích được quảng bá từ các ROUTER hàng xóm
        all_dests = set()
        all_dests.add(self.addr)
        for vec in self.neighbor_vectors.values():
            all_dests.update(vec.keys())

        # Chạy thuật toán Bellman-Ford dựa trên thông tin từ các Router hàng xóm
        for dest in all_dests:
            if dest == self.addr:
                continue
            best_cost = float('inf')
            best_port = None
            for port, (neighbor, cost_to_neighbor) in self.neighbors.items():
                neighbor_vector = self.neighbor_vectors.get(neighbor, {})
                cost_via_neighbor = cost_to_neighbor + neighbor_vector.get(dest, float('inf'))
                if cost_via_neighbor < best_cost:
                    best_cost = cost_via_neighbor
                    best_port = port
            if best_cost < float('inf'):
                new_distance_vector[dest] = best_cost
                new_forwarding_table[dest] = (best_cost, best_port)

        # Cập nhật trạng thái
        changed = new_distance_vector != self.distance_vector
        self.distance_vector = new_distance_vector
        self.forwarding_table = new_forwarding_table
        return changed

    def handle_packet(self, port, packet):
        """Process incoming packet."""
        if packet.is_traceroute:
            # Xử lí gói tin dữ liệu
            if packet.dst_addr in self.forwarding_table:
                _, next_port = self.forwarding_table[packet.dst_addr]
                if next_port is not None:
                    self.send(next_port, packet)
        elif packet.is_routing:
            # Xử lí gói tin định tuyến
            vector_str = packet.content
            vector = json.loads(vector_str)
            self.neighbor_vectors[packet.src_addr] = vector
            if self.update_forwarding_table():
                self.send_distance_vector()

    def handle_new_link(self, port, endpoint, cost):
        """Handle new link."""
        self.neighbors[port] = (endpoint, cost)
        # Initial distance vector for new neighbor: cost 0 to itself
        self.neighbor_vectors[endpoint] = {endpoint: 0}
        if self.update_forwarding_table():
            self.send_distance_vector()

    def handle_remove_link(self, port):
        """Handle removed link."""
        if port in self.neighbors:
            neighbor, _ = self.neighbors.pop(port)
            self.neighbor_vectors.pop(neighbor, None)
            if self.update_forwarding_table():
                self.send_distance_vector()

    def handle_time(self, time_ms):
        """Handle current time."""
        if time_ms - self.last_time >= self.heartbeat_time:
            self.last_time = time_ms
            self.send_distance_vector()

    def __repr__(self):
        """Representation for debugging in the network visualizer."""
        return f"DVrouter(addr={self.addr}, dv={self.distance_vector})"