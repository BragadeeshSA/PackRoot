// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;
import {MedicineChain as S} from "../src/MedicineChain.sol";
import {vm, Tree} from "./Tree.sol";

/// Random participants act on a fixed set of goods. A separate record is kept here and compared with the contract after every sequence.
/// Both makers use the SAME labels. Per maker: packs 0-8, cartons 0-3 (carton c lists packs 2c, 2c+1, 2c+2, so neighbours list one
/// pack twice), pallet 0 = cartons 0,2 (one batch), pallet 1 = cartons 1,2,3 and pallet 2 = cartons 0,1,3 (mixed batches).
contract Handler {
    S public s; address[8] public P; uint256 public t = 1000; bool public bad; string public why;
    struct M { address holder; address to; uint8 st; uint48 dl; uint8 out; uint8 stops; uint48 batch; }
    M[32] public m;                                   // index = maker * 16 + local number
    mapping(uint256 => mapping(uint256 => bool)) stopped; bool[3][2] rec; mapping(address => bool) bl; mapping(string => uint256) public ok; mapping(string => uint256) public no;
    constructor() {
        s = new S(); vm.warp(t);
        S.Role[8] memory r = [S.Role.Manufacturer, S.Role.Manufacturer, S.Role.Transporter, S.Role.Distributor, S.Role.Distributor, S.Role.Pharmacy, S.Role.Pharmacy, S.Role.Regulator];
        for (uint160 i; i < 8; ++i) { P[i] = address(0x1000 + i); address[] memory a = new address[](1); a[0] = P[i]; s.setParticipants(a, r[i]); }
    }
    function F(string memory w) internal { bad = true; why = w; }
    function done(string memory w, bool success, bool want) internal { if (success != want) F(w); if (success) ok[w]++; else no[w]++; }
    // ---- goods ----
    function lab(uint256 x) internal pure returns (bytes32) { return bytes32(1000 + x); }
    function key(uint256 u) internal view returns (bytes32) { return s.keyOf(uint32(u / 16 + 1), lab(u % 16)); }
    function kids(uint256 x) public pure returns (uint256[] memory c) {
        if (x < 9) return c;
        if (x < 13) { c = new uint256[](3); for (uint256 i; i < 3; ++i) c[i] = 2*(x-9)+i; return c; }
        if (x == 13) { c = new uint256[](2); c[0] = 9; c[1] = 11; return c; }
        c = new uint256[](3); c[0] = x == 14 ? 10 : 9; c[1] = x == 14 ? 11 : 10; c[2] = 12;
    }
    function batchOf(uint256 x) internal pure returns (uint48) { return x < 9 ? 0 : x < 13 ? uint48(1 + (x - 9) % 2) : x == 13 ? 1 : 0; }
    function item(uint256 x, uint48 b) internal pure returns (S.Item memory) { return x < 9 ? S.Item(lab(x), 0, 0, b) : S.Item(lab(x), rootOf(x), uint16(kids(x).length), batchOf(x)); }
    function leaves(uint256 x) internal pure returns (bytes32[] memory v) { uint256[] memory c = kids(x); v = new bytes32[](c.length); for (uint256 i; i < c.length; ++i) { S.Item memory it = item(c[i], batchOf(x)); v[i] = Tree.leaf(it.label, it.root, it.size, it.batch); } }
    function rootOf(uint256 x) internal pure returns (bytes32) { return x < 9 ? bytes32(0) : Tree.root(leaves(x)); }
    function barred(uint256 u) internal view returns (bool) { return m[u].stops > 0 || rec[u / 16][m[u].batch]; }
    function who(uint8 w, address right) internal view returns (address a) { a = w % 5 == 0 ? P[(w / 5) % 8] : right; if (a == address(0)) a = P[w % 8]; }
    /// Three times in four the next unit in the wanted state is chosen, so that rare steps are reached.
    function find(uint256 i, uint8 w, uint8 st, uint256 lo, uint256 n) internal view returns (uint256 u) { for (uint256 q; q < 2 * n; ++q) { uint256 j = (i + q) % (2 * n); u = (j / n) * 16 + lo + j % n; if (w % 4 == 0 || m[u].st == st) return u; } }
    // ---- steps ----
    function tick(uint8 k) external { t += k % 5; vm.warp(t); }
    function register(uint8 w, uint8 x, uint8 b) external {
        x = x % 16; address a = P[w % 9 == 8 ? 3 : w % 2]; uint256 mk = a == P[1] ? 1 : 0; uint256 u = mk * 16 + x; uint48 bt = x < 9 ? 1 + b % 2 : batchOf(x);
        bool want = a != P[3] && !bl[a] && m[u].st == 0;
        S.Level l = x < 9 ? S.Level.Pack : x < 13 ? S.Level.Carton : S.Level.Pallet;
        bytes32 r = rootOf(x); uint16 z = uint16(kids(x).length);
        vm.prank(a); try s.register(lab(x), l, z, bt, r, 0) { done("register", true, want); m[u] = M(a, address(0), 1, 0, 0, 0, bt); } catch { done("register", false, want); }
    }
    function ship(uint8 i, uint8 to, uint8 d, uint8 w) external {
        uint256 u = find(i, w, 1, 0, 16); M storage x = m[u]; address a = who(w, x.holder); address b = P[to % 8]; uint48 dl = uint48(t + d % 7);
        bool want = x.st == 1 && a == x.holder && b != a && to % 8 != 7 && !bl[b] && !bl[a] && dl > t && (!barred(u) || b == P[u / 16]); bytes32 k = key(u);
        vm.prank(a); try s.ship(k, b, dl) { done("ship", true, want); x.st = 2; x.to = b; x.dl = dl; } catch { done("ship", false, want); }
    }
    function receive_(uint8 i, uint8 w) external {
        uint256 u = find(i, w, 2, 0, 16); M storage x = m[u]; address a = who(w, x.to); bool want = x.st == 2 && a == x.to && t < x.dl && !bl[a]; bytes32 k = key(u);
        vm.prank(a); try s.receiveUnit(k) { done("receive", true, want); x.st = 1; x.holder = a; } catch { done("receive", false, want); }
    }
    function takeBack(uint8 i, uint8 w) external {
        uint256 u = find(i, w, 2, 0, 16); M storage x = m[u]; address a = who(w, x.holder); bool want = x.st == 2 && a == x.holder && t >= x.dl && !bl[a]; bytes32 k = key(u);
        vm.prank(a); try s.takeBack(k) { done("takeBack", true, want); x.st = 1; } catch { done("takeBack", false, want); }
    }
    function _give(uint256 u, uint256 c, address a, uint48 b) internal { m[c] = M(a, address(0), 1, 0, 0, 0, b); if (stopped[u][c]) { stopped[u][c] = false; m[u].stops--; } }
    function takeOut(uint8 i, uint8 j, uint8 w, uint8 wrong) external {
        uint256 u = find(i, w, 1, 9, 7); uint256[] memory c = kids(u % 16); j = uint8(j % c.length); M storage x = m[u]; address a = who(w, x.holder);
        S.Item memory it = item(c[j], batchOf(u % 16)); if (wrong % 8 == 0) it.label = bytes32(uint256(7)); if (wrong % 8 == 1) it.batch += 1; if (wrong % 8 == 2) it.size += 1;
        uint256 v = (u / 16) * 16 + c[j]; bool want = x.st == 1 && a == x.holder && wrong % 8 > 2 && m[v].st == 0 && !bl[a];
        bytes32[] memory p = Tree.proof(leaves(u % 16), j); bytes32 k = key(u);
        vm.prank(a); try s.takeOut(k, it, p) { done("takeOut", true, want); _give(u, v, a, it.batch); if (++x.out == c.length) x.st = 4; } catch { done("takeOut", false, want); }
    }
    function openAll(uint8 i, uint8 w, uint8 wrong) external {
        uint256 u = find(i, w, 1, 9, 4); uint256[] memory c = kids(u % 16); M storage x = m[u]; address a = who(w, x.holder); bytes32[] memory l = new bytes32[](wrong % 7 == 0 ? 2 : 3); bool fresh = true;
        for (uint256 q; q < 3; ++q) { if (q < l.length) l[q] = lab(c[q]); if (m[(u / 16) * 16 + c[q]].st != 0) fresh = false; } if (wrong % 7 == 1) l[0] = bytes32(uint256(7));
        bool want = x.st == 1 && a == x.holder && x.out == 0 && fresh && wrong % 7 > 1 && !bl[a]; bytes32 k = key(u);
        vm.prank(a); try s.openAll(k, l) { done("openAll", true, want); for (uint256 q; q < 3; ++q) _give(u, (u / 16) * 16 + c[q], a, x.batch); x.out = 3; x.st = 4; } catch { done("openAll", false, want); }
    }
    function sell(uint8 i, uint8 w) external {
        uint256 u = find(i, w, 1, 0, 9); M storage x = m[u]; address a = who(w, x.holder); bool want = x.st == 1 && a == x.holder && (a == P[5] || a == P[6]) && u % 16 < 9 && !barred(u) && !bl[a]; bytes32 k = key(u);
        vm.prank(a); try s.sell(k) { done("sell", true, want); x.st = 3; } catch { done("sell", false, want); }
    }
    function recall(uint8 mk, uint8 b, uint8 w) external {
        if (w % 4 != 0) return; mk = mk % 2; b = 1 + b % 2; address a = P[(w / 4) % 8]; bool want = (a == P[mk] || a == P[7]) && !bl[a];
        vm.prank(a); try s.recall(mk + 1, b, 0) { done("recall", true, want); rec[mk][b] = true; } catch { done("recall", false, want); }
    }
    function stop(uint8 i, uint8 j, uint8 w) external {
        uint256 u = find(i, w, 1, 13, 3); uint256[] memory c = kids(u % 16); j = uint8(j % c.length); M storage x = m[u]; address a = who(w, w % 2 == 0 ? P[7] : P[u / 16]); uint256 v = (u / 16) * 16 + c[j];
        bool want = (x.st == 1 || x.st == 2) && (a == P[7] || a == P[u / 16]) && !bl[a] && u % 16 != 13 && rec[u / 16][batchOf(c[j])] && m[v].st == 0 && !stopped[u][v];
        S.Item memory it = item(c[j], 0); bytes32[] memory p = Tree.proof(leaves(u % 16), j); bytes32 k = key(u);
        vm.prank(a); try s.stop(k, it, p) { done("stop", true, want); stopped[u][v] = true; x.stops++; } catch { done("stop", false, want); }
    }
    function block_(uint8 i, uint8 w, bool b) external {
        if (w % 6 != 0) return; address a = P[(w / 6) % 8]; address x = P[i % 7]; if (i % 3 != 0) b = false;
        vm.prank(a); try s.setBlocked(x, b) { if (a != P[7]) F("block"); bl[x] = b; } catch { if (a == P[7]) F("block refused"); }
    }
    function check() external view {
        for (uint256 u; u < 32; ++u) { S.UnitView memory a = s.getUnit(key(u)); M storage x = m[u];
            require(uint8(a.state) == x.st && a.holder == x.holder && a.out == x.out && a.stops == x.stops && a.batch == x.batch, "record");
            if (x.st != 0) { require(a.maker == u / 16 + 1, "maker"); require(s.isBarred(key(u)) == barred(u), "recall"); require(a.out <= a.size, "count"); } }
    }
}
contract ReachTest {
    event Reached(string op, uint256 accepted, uint256 refused);
    function run(uint256 from, uint256 to) internal {
        string[10] memory nm = ["register", "ship", "receive", "takeBack", "takeOut", "openAll", "sell", "recall", "stop", ""]; uint256[10] memory y; uint256[10] memory z;
        for (uint256 r = from; r < to; ++r) { Handler h = new Handler();
            for (uint256 i; i < 500; ++i) { uint256 k = uint256(keccak256(abi.encode(r, i))); uint8 a = uint8(k >> 8); uint8 b = uint8(k >> 16); uint8 c = uint8(k >> 24); uint8 d = uint8(k >> 32); uint256 q = k % 20;
                if (q == 0) h.tick(a); else if (q < 4) h.register(a, b, c); else if (q < 7) h.ship(a, b, c, d); else if (q < 11) h.receive_(a, b); else if (q == 11) h.takeBack(a, b);
                else if (q < 15) h.takeOut(a, b, c, d); else if (q == 15) h.openAll(a, b, c); else if (q == 16) h.sell(a, b); else if (q == 17) h.recall(a, b, c); else if (q == 18) h.stop(a, b, c); else h.block_(a, b, true);
                if (i % 25 == 0) h.check(); }
            require(!h.bad(), h.why()); h.check(); for (uint256 j; j < 9; ++j) { y[j] += h.ok(nm[j]); z[j] += h.no(nm[j]); } }
        for (uint256 j; j < 9; ++j) emit Reached(nm[j], y[j], z[j]);
    }
    function test_reach() public { run(0, 120); }
}
contract InvariantTest {
    Handler h; function setUp() public { h = new Handler(); }
    function targetContracts() public view returns (address[] memory r) { r = new address[](1); r[0] = address(h); }
    function invariant_matches_separate_record() public view { require(!h.bad(), h.why()); h.check(); }
}
