// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;
import "./Gas.t.sol";
/// Boxes whose packs are all taken out one by one (Algorithm 1) instead of by whole cartons, and the case that limits Theorem 4.
contract SingleTest is GasTest {
    function single(uint256 c, uint256 k, uint256 h) internal {
        S s = new S(); join(s); vm.prank(A); s.register(keccak256("warm"), S.Level.Pack, 0, 7, 0, DOC); total = 0; ntx = 0;
        (bytes32[] memory v, bytes32[] memory r) = pallet(c, k, false); bytes32 L = keccak256("box");
        vm.prank(A); s.register(L, S.Level.Pallet, uint16(c), 7, Tree.root(v), DOC); g(); address a = hand(s, ky(L), h);
        for (uint256 i; i < c; ++i) { S.Item memory it = S.Item(ct(i), r[i], uint16(k), 7); bytes32[] memory p = Tree.proof(v, i); vm.prank(a); s.takeOut(ky(L), it, p); g();
            bytes32[] memory w = leaves(i, k, 7); for (uint256 j; j < k; ++j) { it = S.Item(pk(i, j), 0, 0, 7); p = Tree.proof(w, j); vm.prank(a); s.takeOut(ky(ct(i)), it, p); g(); } }
        assert(s.getUnit(ky(L)).state == S.State.Empty);
        o("results/single.csv", string.concat(string.concat(T(c), ",", T(k), ",", T(h)), string.concat(",", T(ntx), ",", T(total))));
    }
    function test_single() public { single(48, 24, 1); single(48, 24, 2); single(48, 24, 3); single(48, 24, 5); }
    function test_label_used_elsewhere() public {
        S s = new S(); join(s); bytes32 K = ky(ct(0)); vm.prank(A); s.register(ct(0), S.Level.Carton, 2, 7, Tree.root(leaves(0, 2, 7)), DOC);
        bytes32[] memory l = new bytes32[](1); l[0] = pk(0, 0); vm.prank(A); s.registerPacks(l, 7, DOC);
        S.Item memory it = S.Item(pk(0, 1), 0, 0, 7); bytes32[] memory p = Tree.proof(leaves(0, 2, 7), 1); vm.prank(A); s.takeOut(K, it, p);
        assert(s.getUnit(ky(pk(0, 0))).state == S.State.Held && s.getUnit(ky(pk(0, 1))).state == S.State.Held); assert(s.getUnit(K).state != S.State.Empty); // both items have records, the carton is not empty
    }
}
