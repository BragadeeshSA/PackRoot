// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;
import {PackNFT, PackMulti, TreeNFT} from "../src/Tokens.sol";
import {vm} from "./Tree.sol";
/// Gas of the token systems for one box of 48 x 24 packs, 192 packs per call, whole transactions (run with --isolate).
contract TokensTest {
    address[6] P; uint256 total;
    constructor() { for (uint256 i; i < 6; ++i) P[i] = address(uint160(uint256(keccak256(abi.encode("p", i))))); }
    function g() internal { total += vm.lastCallGas().gasTotalUsed; }
    function id(uint256 c, uint256 i) internal pure returns (uint256) { return uint256(keccak256(abi.encode("pack", c, i))); }
    function out(string memory n, uint256 H) internal { vm.writeLine("results/tokens.csv", string.concat(n, ",", vm.toString(H), ",", vm.toString(total))); total = 0; }
    function part(uint256 q) internal pure returns (uint256[] memory a, uint256[] memory o) { a = new uint256[](192); o = new uint256[](192); for (uint256 i; i < 192; ++i) { a[i] = id(q * 8 + i / 24, i % 24); o[i] = 1; } }
    function carton(uint256 c) internal pure returns (uint256[] memory a) { a = new uint256[](24); for (uint256 i; i < 24; ++i) a[i] = id(c, i); }
    function test_tokens() public { uint256[5] memory Hs = [uint256(0), 1, 2, 3, 5]; for (uint256 h; h < 5; ++h) { one(Hs[h]); two(Hs[h]); three(Hs[h]); } }
    function one(uint256 H) internal { PackNFT t = new PackNFT(); for (uint256 q; q < 6; ++q) { (uint256[] memory a,) = part(q); vm.prank(P[0]); t.mintMany(a); g(); } for (uint256 i; i < H; ++i) for (uint256 q; q < 6; ++q) { (uint256[] memory a,) = part(q); vm.prank(P[i]); t.moveMany(P[i + 1], a); g(); } require(t.ownerOf(id(47, 23)) == P[H]); out("erc721", H); }
    function two(uint256 H) internal { PackMulti t = new PackMulti(); for (uint256 q; q < 6; ++q) { (uint256[] memory a, uint256[] memory o) = part(q); vm.prank(P[0]); t.mintMany(a, o); g(); } for (uint256 i; i < H; ++i) for (uint256 q; q < 6; ++q) { (uint256[] memory a, uint256[] memory o) = part(q); vm.prank(P[i]); t.safeBatchTransferFrom(P[i], P[i + 1], a, o, ""); g(); } require(t.balanceOf(P[H], id(47, 23)) == 1); out("erc1155", H); }
    function three(uint256 H) internal { TreeNFT t = new TreeNFT(); vm.prank(P[0]); t.mint(1); g(); uint256[] memory cs = new uint256[](48); for (uint256 c; c < 48; ++c) cs[c] = 1000 + c; vm.prank(P[0]); t.mintInto(1, cs); g(); for (uint256 c; c < 48; ++c) { uint256[] memory a = carton(c); vm.prank(P[0]); t.mintInto(1000 + c, a); g(); } for (uint256 i; i < H; ++i) { vm.prank(P[i]); t.moveTree(P[i + 1], 1); g(); } require(t.ownerOf(id(47, 23)) == P[H] && t.ownerOf(1) == P[H]); out("tree721", H); }
}
