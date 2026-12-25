// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;
import {MedicineChain as S} from "../src/MedicineChain.sol";
import {Linked} from "../src/Linked.sol";
import {vm, Tree} from "./Tree.sol";

/// Gas of whole transactions (run with --isolate). A = maker, B and C = distributors, D = pharmacy, G = regulator.
contract GasTest {
    address constant A = address(uint160(uint256(keccak256("a")))); address constant B = address(uint160(uint256(keccak256("b")))); address constant C = address(uint160(uint256(keccak256("c")))); address constant D = address(uint160(uint256(keccak256("d")))); address constant G = address(uint160(uint256(keccak256("g"))));
    uint48 constant FAR = 4_000_000_000; bytes32 constant DOC = keccak256("doc"); uint256 total; uint256 ntx;
    function g() internal returns (uint256 x) { x = vm.lastCallGas().gasTotalUsed; total += x; ntx++; }
    function o(string memory f, string memory l) internal { vm.writeLine(f, l); }
    function ky(bytes32 l) internal pure returns (bytes32) { return keccak256(abi.encode(uint256(1), l)); }
    function T(uint256 x) internal pure returns (string memory) { return vm.toString(x); }
    function join(S s) internal { address[] memory a = new address[](1); a[0] = A; s.setParticipants(a, S.Role.Manufacturer); a = new address[](2); a[0] = B; a[1] = C; s.setParticipants(a, S.Role.Distributor); a = new address[](1); a[0] = D; s.setParticipants(a, S.Role.Pharmacy); a[0] = G; s.setParticipants(a, S.Role.Regulator); vm.warp(1_800_000_000); }
    function pk(uint256 c, uint256 i) internal pure returns (bytes32) { return keccak256(abi.encode("pack", c, i)); }
    function ct(uint256 c) internal pure returns (bytes32) { return keccak256(abi.encode("carton", c)); }
    function labs(uint256 c, uint256 a, uint256 n) internal pure returns (bytes32[] memory l) { l = new bytes32[](n); for (uint256 i; i < n; ++i) l[i] = pk(c, a + i); }
    function leaves(uint256 c, uint256 k, uint48 b) internal pure returns (bytes32[] memory v) { v = new bytes32[](k); for (uint256 i; i < k; ++i) v[i] = Tree.leaf(pk(c, i), 0, 0, b); }
    function pallet(uint256 c, uint256 k, bool mixed) internal pure returns (bytes32[] memory v, bytes32[] memory r) { v = new bytes32[](c); r = new bytes32[](c); for (uint256 i; i < c; ++i) { uint48 b = mixed ? uint48(7 + i % 2) : 7; r[i] = Tree.root(leaves(i, k, b)); v[i] = Tree.leaf(ct(i), r[i], uint16(k), b); } }

    function test_steps() public {
        S s = new S(); join(s); (bytes32[] memory v, bytes32[] memory r) = pallet(48, 24, true); string memory f = "results/steps.csv"; bytes32 P = keccak256("P");
        for (uint256 l = 1; l < 4; ++l) { bytes32 q = bytes32(l + 50); vm.prank(A); s.register(q, S.Level(l), l == 1 ? 0 : 24, 7, l == 1 ? bytes32(0) : keccak256("r"), DOC); o(f, string.concat("register_", T(l), ",", T(g())));
            bytes32 k = ky(q); vm.prank(A); s.ship(k, B, FAR); o(f, string.concat("ship_", T(l), ",", T(g()))); vm.prank(B); s.receiveUnit(k); o(f, string.concat("receive_", T(l), ",", T(g())));
            vm.prank(B); s.ship(k, C, 1_800_000_100); o(f, string.concat("ship_later_", T(l), ",", T(g()))); vm.warp(1_800_000_100); vm.prank(B); s.takeBack(k); o(f, string.concat("return_", T(l), ",", T(g()))); vm.warp(1_800_000_000); }
        vm.prank(A); s.register(P, S.Level.Pallet, 48, 0, Tree.root(v), DOC); o(f, string.concat("register_mixed,", T(g()))); bytes32 K = ky(P);
        vm.prank(A); s.ship(K, D, FAR); g(); vm.prank(D); s.receiveUnit(K); g();
        S.Item memory it = S.Item(ct(1), r[1], 24, 8); bytes32[] memory p = Tree.proof(v, 1);
        vm.prank(G); s.recall(1, 8, DOC); o(f, string.concat("recall,", T(g()))); vm.prank(G); s.stop(K, it, p); o(f, string.concat("stop,", T(g())));
        vm.prank(D); s.takeOut(K, it, p); o(f, string.concat("take_stopped_carton,", T(g())));
        it = S.Item(ct(0), r[0], 24, 7); vm.prank(D); s.takeOut(K, it, Tree.proof(v, 0)); g();
        it = S.Item(pk(0, 3), 0, 0, 7); vm.prank(D); s.takeOut(ky(ct(0)), it, Tree.proof(leaves(0, 24, 7), 3)); g(); vm.prank(D); s.sell(ky(pk(0, 3))); o(f, string.concat("sell,", T(g())));
    }
    /// n, position, proof length, gas. Packs from groups of different size; cartons from pallets of different size.
    function test_depth() public {
        uint256[12] memory ns = [uint256(2),5,10,20,24,37,48,100,200,500,1152,2048];
        for (uint256 q; q < 12; ++q) { uint256 n = ns[q]; S s = new S(); join(s); bytes32[] memory v = leaves(0, n, 7); vm.prank(A); s.register(ct(0), S.Level.Carton, uint16(n), 7, Tree.root(v), DOC); bytes32 K = ky(ct(0));
            for (uint256 j; j < (n < 9 ? n - 1 : 8); ++j) { uint256 i = n < 9 ? j : (j * 97 + 5) % n; if (s.getUnit(ky(pk(0, i))).state != S.State.None) continue; bytes32[] memory p = Tree.proof(v, i); S.Item memory it = S.Item(pk(0, i), 0, 0, 7); vm.prank(A); s.takeOut(K, it, p); o("results/depth.csv", string.concat("pack,", T(n), ",", T(i), string.concat(",", T(p.length), ",", T(g())))); } }
        uint256[6] memory cs = [uint256(4),10,24,48,75,100];
        for (uint256 q; q < 6; ++q) { uint256 n = cs[q]; S s = new S(); join(s); (bytes32[] memory v, bytes32[] memory r) = pallet(n, 24, false); vm.prank(A); s.register(keccak256("P"), S.Level.Pallet, uint16(n), 7, Tree.root(v), DOC); bytes32 K = ky(keccak256("P"));
            for (uint256 j; j < (n < 9 ? n - 1 : 8); ++j) { uint256 i = (j * 7 + 3) % n; if (s.getUnit(ky(ct(i))).state != S.State.None) continue; bytes32[] memory p = Tree.proof(v, i); S.Item memory it = S.Item(ct(i), r[i], 24, 7); vm.prank(A); s.takeOut(K, it, p); o("results/depth.csv", string.concat("carton,", T(n), ",", T(i), string.concat(",", T(p.length), ",", T(g())))); } }
    }
    function test_many() public {
        uint256[6] memory ns = [uint256(2),10,24,50,100,200];
        for (uint256 q; q < 6; ++q) { uint256 n = ns[q]; Linked s = new Linked(); join(s); bytes32[] memory l = labs(0, 0, n); string memory z = string.concat(",", T(n), ","); string memory f = "results/many.csv"; bytes32[] memory k = new bytes32[](n); for (uint256 i; i < n; ++i) k[i] = ky(l[i]);
            vm.prank(A); s.registerPacks(l, 7, DOC); o(f, string.concat("flat_register", z, T(g()))); vm.prank(A); s.shipMany(k, B, FAR); o(f, string.concat("flat_ship", z, T(g()))); vm.prank(B); s.receiveMany(k); o(f, string.concat("flat_receive", z, T(g()))); vm.prank(B); s.shipMany(k, C, FAR); o(f, string.concat("flat_ship_later", z, T(g()))); vm.prank(C); s.receiveMany(k); o(f, string.concat("flat_receive_later", z, T(g())));
            l = labs(1, 0, n); vm.prank(A); s.register(ct(1), S.Level.Carton, uint16(n), 7, Tree.root(leaves(1, n, 7)), DOC); vm.prank(A); s.openAll(ky(ct(1)), l); o(f, string.concat("tree_open", z, T(g())));
            l = labs(2, 0, n); vm.prank(A); s.registerTop(ct(2), S.Level.Carton, uint16(n), 7, DOC); vm.prank(A); s.pack(l, ky(ct(2)), ky(ct(2)), S.Level.Pack, 0); o(f, string.concat("linked_pack", z, T(g()))); vm.prank(A); s.unpack(ky(ct(2)), l); o(f, string.concat("linked_open", z, T(g()))); }
    }
    // ---- one pallet from start to end; every transaction is executed. d: 0 record per pack, 1 linked, 2 fingerprint. mode: 0 closed, 1 one pack from each of 5 cartons, 2 everything opened ----
    function hand(S s, bytes32 k, uint256 h) internal returns (address a) { a = A; for (uint256 i; i < h; ++i) { address b = i % 2 == 0 ? B : C; vm.prank(a); s.ship(k, b, FAR); g(); vm.prank(b); s.receiveUnit(k); g(); a = b; } }
    function flat(Linked s, uint256 n, uint256 h) internal { for (uint256 x; x < n; x += 192) { bytes32[] memory l = labs(0, x, n - x < 192 ? n - x : 192); vm.prank(A); s.registerPacks(l, 7, DOC); g(); address a = A; for (uint256 i; i < l.length; ++i) l[i] = ky(l[i]); for (uint256 i; i < h; ++i) { address b = i % 2 == 0 ? B : C; vm.prank(a); s.shipMany(l, b, FAR); g(); vm.prank(b); s.receiveMany(l); g(); a = b; } } }
    function link(Linked s, uint256 c, uint256 k, uint256 h, uint256 mode) internal {
        bytes32 P = keccak256("P"); vm.prank(A); s.registerTop(P, S.Level.Pallet, uint16(c), 7, DOC); g(); P = ky(P); bytes32[] memory l = new bytes32[](c); for (uint256 i; i < c; ++i) l[i] = ct(i); vm.prank(A); s.pack(l, P, P, S.Level.Carton, uint16(k)); g();
        for (uint256 i; i < c; ++i) { vm.prank(A); s.pack(labs(i, 0, k), ky(ct(i)), P, S.Level.Pack, 0); g(); } address a = hand(s, P, h);
        if (mode == 2) { vm.prank(a); s.unpack(P, l); g(); }
        if (mode > 0) for (uint256 i; i < (mode == 1 ? 5 : c); ++i) { if (mode == 1) { bytes32[] memory e = new bytes32[](1); e[0] = ct(i); vm.prank(a); s.unpack(P, e); g(); } vm.prank(a); s.unpack(ky(ct(i)), labs(i, 0, mode == 1 ? 1 : k)); g(); }
    }
    function fing(S s, uint256 c, uint256 k, uint256 h, uint256 mode) internal {
        (bytes32[] memory v, bytes32[] memory r) = pallet(c, k, false); bytes32 P = keccak256("P"); vm.prank(A); s.register(P, S.Level.Pallet, uint16(c), 7, Tree.root(v), DOC); g(); P = ky(P); address a = hand(s, P, h);
        if (mode > 0) for (uint256 i; i < (mode == 1 ? 5 : c); ++i) { S.Item memory it = S.Item(ct(i), r[i], uint16(k), 7); vm.prank(a); s.takeOut(P, it, Tree.proof(v, i)); g(); bytes32 K = ky(ct(i));
            if (mode == 2) { vm.prank(a); s.openAll(K, labs(i, 0, k)); g(); } else { it = S.Item(pk(i, 0), 0, 0, 7); vm.prank(a); s.takeOut(K, it, Tree.proof(leaves(i, k, 7), 0)); g(); } }
    }
    function run(uint256 c, uint256 k, uint256 h) internal { for (uint256 d; d < 3; ++d) for (uint256 mode; mode < 3; ++mode) { if (d == 0 && mode > 0) continue; Linked s = new Linked(); join(s); vm.prank(A); s.register(keccak256("warm"), S.Level.Pack, 0, 7, 0, DOC); total = 0; ntx = 0;
        if (d == 0) flat(s, c * k, h); else if (d == 1) link(s, c, k, h, mode); else fing(s, c, k, h, mode);
        o("results/flows.csv", string.concat(string.concat(T(c), ",", T(k), ",", T(h)), string.concat(",", T(d), ",", T(mode)), string.concat(",", T(ntx), ",", T(total)))); } }
    function test_flows() public { uint256[5] memory H = [uint256(0),1,2,3,5]; for (uint256 i; i < 5; ++i) run(48, 24, H[i]); run(20, 10, 1); run(20, 10, 3); run(20, 50, 1); run(20, 50, 3); }
}
