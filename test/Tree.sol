// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;
interface Vm { function prank(address) external; function warp(uint256) external; struct Gas { uint64 gasLimit; uint64 gasTotalUsed; uint64 gasMemoryUsed; int64 gasRefunded; uint64 gasRemaining; } function lastCallGas() external returns (Gas memory); function writeLine(string calldata, string calldata) external; function toString(uint256) external pure returns (string memory); }
Vm constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));
/// Merkle tree over a packing list. An odd last value is carried up unchanged.
library Tree {
    function leaf(bytes32 l, bytes32 r, uint16 s, uint48 b) internal pure returns (bytes32) { return keccak256(abi.encode(keccak256(abi.encode(l, r, s, b)))); }
    function pair(bytes32 a, bytes32 b) internal pure returns (bytes32) { return a < b ? keccak256(abi.encode(a, b)) : keccak256(abi.encode(b, a)); }
    function up(bytes32[] memory v) internal pure returns (bytes32[] memory w) { w = new bytes32[]((v.length + 1) / 2); for (uint256 i; i < w.length; ++i) w[i] = 2*i+1 < v.length ? pair(v[2*i], v[2*i+1]) : v[2*i]; }
    function root(bytes32[] memory v) internal pure returns (bytes32) { while (v.length > 1) v = up(v); return v[0]; }
    function proof(bytes32[] memory v, uint256 i) internal pure returns (bytes32[] memory p) {
        bytes32[] memory q = new bytes32[](20); uint256 n; while (v.length > 1) { if ((i ^ 1) < v.length) q[n++] = v[i ^ 1]; i /= 2; v = up(v); }
        p = new bytes32[](n); for (uint256 j; j < n; ++j) p[j] = q[j];
    }
}
