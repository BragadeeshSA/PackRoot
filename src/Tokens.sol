// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;
import {ERC721} from "../lib/openzeppelin/token/ERC721/ERC721.sol";
import {ERC1155} from "../lib/openzeppelin/token/ERC1155/ERC1155.sol";

/// Comparison systems on the unchanged token library OpenZeppelin 5.4.0 (MIT licence).
/// They keep the owner of each pack only: no deadline, no confirmation by the receiver, no recall, no packing list.
contract PackNFT is ERC721 {
    constructor() ERC721("Pack", "P") {}
    function mintMany(uint256[] calldata ids) external { for (uint256 i; i < ids.length; ++i) _mint(msg.sender, ids[i]); }
    function moveMany(address to, uint256[] calldata ids) external { for (uint256 i; i < ids.length; ++i) transferFrom(msg.sender, to, ids[i]); }
}
contract PackMulti is ERC1155 {
    constructor() ERC1155("") {}
    function mintMany(uint256[] calldata ids, uint256[] calldata one) external { _mintBatch(msg.sender, ids, one, ""); }
}
/// Parent and child tokens in which the owner of every descendant is changed when a group is moved, as described for hierarchical tokens.
contract TreeNFT is ERC721 {
    mapping(uint256 => uint256) public parentOf; mapping(uint256 => uint256[]) internal childrenOf;
    constructor() ERC721("Tree", "T") {}
    function mint(uint256 id) external { _mint(msg.sender, id); }
    function mintInto(uint256 parent, uint256[] calldata ids) external { require(ownerOf(parent) == msg.sender); for (uint256 i; i < ids.length; ++i) { _mint(msg.sender, ids[i]); parentOf[ids[i]] = parent; childrenOf[parent].push(ids[i]); } }
    function moveTree(address to, uint256 id) public { uint256[] storage c = childrenOf[id]; for (uint256 i; i < c.length; ++i) moveTree(to, c[i]); transferFrom(msg.sender, to, id); }
}
