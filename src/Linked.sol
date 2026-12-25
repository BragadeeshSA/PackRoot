// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;
import {MedicineChain} from "./MedicineChain.sol";

/// Comparison design with the same rules and the same compact record. At registration every pack and carton gets its record,
/// which names the unit it is packed in (by number, in the field of the holder). Taking out changes this one record only.
contract Linked is MedicineChain {
    uint32 public containers;
    mapping(bytes32 => uint32) public numberOf;
    event Packed(bytes32 indexed parent, uint256 n);
    function registerTop(bytes32 label, Level level, uint16 size, uint48 batch, bytes32 docHash) external {
        Info memory m = _me(); if (m.role != Role.Manufacturer) revert NotAllowed();
        bytes32 k = keyOf(m.no, label); _create(k, label, level, size, batch, m.no, 0, docHash); numberOf[k] = ++containers;
    }
    /// top: the unit that is still held; it is the parent itself, or the unit in which the parent is packed.
    function pack(bytes32[] calldata labels, bytes32 parent, bytes32 top, Level level, uint16 size) external {
        Info memory m = _me(); if (m.role != Role.Manufacturer) revert NotAllowed();
        Unit memory t = units[top]; uint32 no = numberOf[parent];
        if (t.state != State.Held || t.holder != m.no || no == 0) revert WrongState();
        if (parent != top && (units[parent].state != State.Inside || units[parent].holder != numberOf[top])) revert WrongState();
        for (uint256 i; i < labels.length; ++i) {
            bytes32 k = keyOf(m.no, labels[i]); if (units[k].state != State.None) revert WrongState();
            units[k] = Unit(no, 0, m.no, 0, t.batch, State.Inside, level, size, 0, 0);
            if (level != Level.Pack) numberOf[k] = ++containers;
        }
        emit Packed(parent, labels.length);
    }
    function unpack(bytes32 parent, bytes32[] calldata labels) external {
        uint32 me = _me().no; Unit memory p = units[parent]; uint32 no = numberOf[parent];
        if (p.state != State.Held) revert WrongState();
        if (p.holder != me) revert NotAllowed();
        for (uint256 i; i < labels.length; ++i) {
            bytes32 k = keyOf(p.maker, labels[i]); Unit memory u = units[k];
            if (u.state != State.Inside || u.holder != no) revert NotOnList();
            u.holder = me; u.state = State.Held; units[k] = u; emit TakenOut(k, parent);
        }
        p.out += uint16(labels.length); if (p.out == p.size) p.state = State.Empty; units[parent] = p;
    }
}
