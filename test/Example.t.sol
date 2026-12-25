// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;
import {MedicineChain as S} from "../src/MedicineChain.sol";
import {vm, Tree} from "./Tree.sol";
/// The worked example of the paper: one outer box, two cartons, three packs each, all of batch 7. One day = 86,400 s.
contract ExampleTest {
    address constant M = address(0xA1); address constant D = address(0xD1); address constant P = address(0xF1); address constant G = address(0x61);
    S s = new S(); bytes32[] lab; event Line(string step, uint256 records, address holder);
    function add(address a, S.Role r) internal { address[] memory x = new address[](1); x[0] = a; s.setParticipants(x, r); }
    function k(bytes32 l) internal view returns (bytes32) { return s.keyOf(1, l); }
    function pk(uint256 c) internal pure returns (bytes32[] memory l) { l = new bytes32[](3); for (uint256 i; i < 3; ++i) l[i] = bytes32(c * 10 + i + 1); }
    function rt(uint256 c) internal pure returns (bytes32) { bytes32[] memory l = pk(c); bytes32[] memory v = new bytes32[](3); for (uint256 i; i < 3; ++i) v[i] = Tree.leaf(l[i], 0, 0, 7); return Tree.root(v); }
    function n() internal view returns (uint256 c) { for (uint256 i; i < lab.length; ++i) if (s.getUnit(k(lab[i])).state != S.State.None) ++c; }
    function day(uint256 d) internal { vm.warp(1_800_000_000 + d * 86400); }
    function dl(uint256 d) internal pure returns (uint48) { return uint48(1_800_000_000 + d * 86400); }
    function chk(string memory t, uint256 want, bytes32 u, address h) internal { emit Line(t, n(), s.getUnit(k(u)).holder); require(n() == want && s.getUnit(k(u)).holder == h, t); }
    function test_example() public {
        add(M, S.Role.Manufacturer); add(D, S.Role.Distributor); add(P, S.Role.Pharmacy); add(G, S.Role.Regulator);
        bytes32 B = "B"; bytes32 C1 = "C1"; bytes32 C2 = "C2"; bytes32[] memory p1 = pk(1); bytes32[] memory p2 = pk(2);
        lab.push(B); lab.push(C1); lab.push(C2); for (uint256 i; i < 3; ++i) { lab.push(p1[i]); lab.push(p2[i]); }
        bytes32[] memory v = new bytes32[](2); v[0] = Tree.leaf(C1, rt(1), 3, 7); v[1] = Tree.leaf(C2, rt(2), 3, 7);
        bytes32 kb = k(B); bytes32 k1 = k(C1); bytes32 k2 = k(C2); bytes32[] memory kp = new bytes32[](3); for (uint256 i; i < 3; ++i) kp[i] = k(p1[i]);
        S.Item memory i1 = S.Item(C1, rt(1), 3, 7); S.Item memory i2 = S.Item(C2, rt(2), 3, 7); bytes32[] memory q1 = Tree.proof(v, 0); bytes32[] memory q2 = Tree.proof(v, 1);
        bytes32 R = Tree.root(v); day(1); vm.prank(M); s.register(B, S.Level.Pallet, 2, 7, R, 0); chk("1 register", 1, B, M);
        vm.prank(M); s.ship(kb, D, dl(10)); chk("2 ship", 1, B, M);
        day(10); vm.prank(D); try s.receiveUnit(kb) { revert("late receipt accepted"); } catch {} vm.prank(M); s.takeBack(kb); chk("3 return", 1, B, M);
        vm.prank(M); s.ship(kb, D, dl(20)); day(15); vm.prank(D); s.receiveUnit(kb); chk("4 receive", 1, B, D);
        vm.prank(D); s.takeOut(kb, i1, q1); chk("5 take out C1", 2, C1, D); require(s.getUnit(kb).out == 1);
        vm.prank(D); try s.takeOut(kb, i1, q1) { revert("second take-out accepted"); } catch {}
        vm.prank(D); s.ship(k1, P, dl(20)); day(16); vm.prank(P); s.receiveUnit(k1); chk("6 C1 to pharmacy", 2, C1, P);
        vm.prank(P); s.openAll(k1, p1); chk("7 open C1", 5, p1[2], P); require(s.getUnit(k1).state == S.State.Empty);
        vm.prank(P); s.sell(kp[0]); chk("8 sell", 5, p1[0], P);
        vm.prank(G); s.recall(1, 7, 0); chk("9 recall", 5, B, D);
        vm.prank(P); try s.sell(kp[1]) { revert("recalled pack sold"); } catch {}
        vm.prank(D); try s.ship(kb, P, dl(30)) { revert("recalled box shipped on"); } catch {}
        vm.prank(D); s.takeOut(kb, i2, q2); chk("10 take out C2", 6, C2, D); require(s.getUnit(kb).state == S.State.Empty);
        vm.prank(D); try s.ship(k2, P, dl(30)) { revert("recalled carton shipped on"); } catch {}
        vm.prank(D); s.ship(k2, M, dl(30)); day(17); vm.prank(M); s.receiveUnit(k2); chk("11 C2 back to M", 6, C2, M);
    }
}
