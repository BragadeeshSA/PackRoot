// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

/// Medicine supply chain on a permissioned ledger. A unit is anything that moves as one thing: a pack, a carton or a pallet.
/// A carton or pallet stores one fingerprint (Merkle root) of its contents. A pack gets its own record only when it leaves its carton.
contract MedicineChain {
    enum Role { None, Manufacturer, Transporter, Distributor, Pharmacy, Regulator }
    enum Level { None, Pack, Carton, Pallet }
    enum State { None, Held, InTransit, Sold, Empty, Inside }   // Inside is used by the comparison design only
    /// The complete record of a unit fills exactly one storage slot (256 bits). Participants are stored by number.
    struct Unit {
        uint32 holder; uint32 receiver; uint32 maker;
        uint48 deadline; uint48 batch;                    // batch 0: mixed pallet
        State state; Level level;
        uint16 size; uint16 out; uint16 stops;            // items packed, items taken out, recalled items still inside
    }
    struct UnitView { address holder; address receiver; uint32 maker; uint48 deadline; uint48 batch; State state; Level level; uint16 size; uint16 out; uint16 stops; bytes32 root; }
    struct Info { Role role; bool blocked; uint32 no; }
    struct Item { bytes32 label; bytes32 root; uint16 size; uint48 batch; }                   // one entry of a packing list; root 0 for a pack

    address public immutable admin;
    address[] public member;                                                                   // number -> address, starts at 1
    mapping(address => Info) public info;
    mapping(bytes32 => Unit) internal units;
    mapping(bytes32 => bytes32) public rootOf;                                                // cartons and pallets only
    mapping(uint32 => mapping(uint48 => bool)) public recalled;                               // maker number, batch
    mapping(bytes32 => mapping(bytes32 => bool)) public stoppedIn;                            // closed pallet, recalled item inside it

    event Participant(address indexed who, uint32 no, Role role, bool blocked);
    event Registered(bytes32 indexed unit, uint32 indexed maker, bytes32 label, Level level, uint48 batch, bytes32 docHash);
    event Shipped(bytes32 indexed unit, address indexed to, uint48 deadline);
    event Received(bytes32 indexed unit, address indexed by);
    event Returned(bytes32 indexed unit);
    event TakenOut(bytes32 indexed unit, bytes32 indexed from);
    event Sold(bytes32 indexed unit);
    event Recalled(uint32 indexed maker, uint48 indexed batch, bytes32 reasonHash);
    event Stopped(bytes32 indexed unit, bytes32 indexed item);

    error NotAllowed();
    error WrongState();
    error WrongTime();
    error NotOnList();

    constructor() { admin = msg.sender; member.push(address(0)); }

    function _me() internal view returns (Info memory i) { i = info[msg.sender]; if (i.role == Role.None || i.blocked) revert NotAllowed(); }

    // ---- Participants and access control ----
    function setParticipants(address[] calldata who, Role role) external {
        if (msg.sender != admin) revert NotAllowed();
        for (uint256 i; i < who.length; ++i) { Info storage p = info[who[i]]; if (p.no == 0) { p.no = uint32(member.length); member.push(who[i]); } p.role = role; emit Participant(who[i], p.no, role, p.blocked); }
    }
    function setBlocked(address who, bool b) external {
        if (_me().role != Role.Regulator) revert NotAllowed();
        Info storage p = info[who]; p.blocked = b; emit Participant(who, p.no, p.role, b);
    }

    // ---- Registration. The record key contains the maker's number, so no other participant can occupy an identifier. ----
    function keyOf(uint32 maker, bytes32 label) public pure returns (bytes32 k) { assembly { mstore(0, maker) mstore(32, label) k := keccak256(0, 64) } }

    function register(bytes32 label, Level level, uint16 size, uint48 batch, bytes32 root, bytes32 docHash) external {
        Info memory m = _me(); if (m.role != Role.Manufacturer) revert NotAllowed();
        if (level == Level.Pack ? (root != 0 || size != 0 || batch == 0) : (level == Level.None || root == 0 || size == 0 || (batch == 0 && level != Level.Pallet))) revert WrongState();
        _create(keyOf(m.no, label), label, level, size, batch, m.no, root, docHash);
    }
    function registerPacks(bytes32[] calldata labels, uint48 batch, bytes32 docHash) external {
        Info memory m = _me(); if (m.role != Role.Manufacturer) revert NotAllowed();
        if (batch == 0) revert WrongState();
        for (uint256 i; i < labels.length; ++i) _create(keyOf(m.no, labels[i]), labels[i], Level.Pack, 0, batch, m.no, 0, docHash);
    }
    function _create(bytes32 k, bytes32 label, Level level, uint16 size, uint48 batch, uint32 maker, bytes32 root, bytes32 docHash) internal {
        _put(k, level, size, batch, maker, maker, root); emit Registered(k, maker, label, level, batch, docHash);
    }
    function _put(bytes32 k, Level level, uint16 size, uint48 batch, uint32 maker, uint32 holder, bytes32 root) internal {
        if (units[k].state != State.None) revert WrongState();
        units[k] = Unit(holder, 0, maker, 0, batch, State.Held, level, size, 0, 0);
        if (root != 0) rootOf[k] = root;
    }

    // ---- Movement. The same steps for a pack, a carton and a pallet. ----
    function ship(bytes32 k, address to, uint48 deadline) external { uint32 me = _me().no; _ship(k, me, _to(to, deadline), to, deadline); }
    function shipMany(bytes32[] calldata ks, address to, uint48 deadline) external { uint32 me = _me().no; uint32 no = _to(to, deadline); for (uint256 i; i < ks.length; ++i) _ship(ks[i], me, no, to, deadline); }
    function _to(address to, uint48 deadline) internal view returns (uint32) {
        Info memory r = info[to];
        if (to == msg.sender || r.role == Role.None || r.role == Role.Regulator || r.blocked) revert NotAllowed();
        if (deadline <= block.timestamp) revert WrongTime();
        return r.no;
    }
    function _ship(bytes32 k, uint32 me, uint32 no, address to, uint48 deadline) internal {
        Unit memory u = units[k];
        if (u.state != State.Held) revert WrongState();
        if (u.holder != me) revert NotAllowed();
        if (_barred(u) && no != u.maker) revert NotAllowed();                                 // recalled goods can only go back to the maker
        u.state = State.InTransit; u.deadline = deadline; u.receiver = no; units[k] = u;
        emit Shipped(k, to, deadline);
    }
    /// Valid only before the deadline.
    function receiveUnit(bytes32 k) external { _receive(k, _me().no); }
    function receiveMany(bytes32[] calldata ks) external { uint32 me = _me().no; for (uint256 i; i < ks.length; ++i) _receive(ks[i], me); }
    function _receive(bytes32 k, uint32 me) internal {
        Unit memory u = units[k];
        if (u.state != State.InTransit) revert WrongState();
        if (u.receiver != me) revert NotAllowed();
        if (block.timestamp >= u.deadline) revert WrongTime();
        u.holder = me; u.state = State.Held; units[k] = u;
        emit Received(k, msg.sender);
    }
    /// Valid only from the deadline on, so a shipment is never both received and returned.
    function takeBack(bytes32 k) external {
        uint32 me = _me().no; Unit memory u = units[k];
        if (u.state != State.InTransit) revert WrongState();
        if (u.holder != me) revert NotAllowed();
        if (block.timestamp < u.deadline) revert WrongTime();
        u.state = State.Held; units[k] = u;
        emit Returned(k);
    }

    // ---- Opening ----
    /// Takes one carton or pack out of a unit. The proof shows that it is on the packing list.
    function takeOut(bytes32 from, Item calldata it, bytes32[] calldata proof) external {
        uint32 me = _me().no; Unit memory p = units[from];
        if (p.state != State.Held) revert WrongState();
        if (p.holder != me) revert NotAllowed();
        _check(rootOf[from], p.batch, it, proof);
        bytes32 k = keyOf(p.maker, it.label);
        _put(k, it.root == 0 ? Level.Pack : Level.Carton, it.size, it.batch, p.maker, me, it.root);
        if (p.stops != 0 && stoppedIn[from][k]) { delete stoppedIn[from][k]; --p.stops; }
        ++p.out; if (p.out == p.size) p.state = State.Empty;
        units[from] = p;
        emit TakenOut(k, from);
    }
    /// Opens a carton completely. The whole list of labels is supplied and the fingerprint is computed again, so no proofs are needed.
    /// A partly opened carton is refused by _put, because one of its packs already has a record.
    function openAll(bytes32 from, bytes32[] calldata labels) external {
        uint32 me = _me().no; Unit memory p = units[from]; uint256 n = labels.length;
        if (p.state != State.Held || n != p.size) revert WrongState();
        if (p.holder != me) revert NotAllowed();
        if (p.batch == 0) revert WrongState();
        bytes32[] memory t = new bytes32[](n);
        for (uint256 i; i < n; ++i) {
            bytes32 k = keyOf(p.maker, labels[i]); t[i] = _leaf(labels[i], 0, 0, p.batch);
            _put(k, Level.Pack, 0, p.batch, p.maker, me, 0); emit TakenOut(k, from);
        }
        while (n > 1) { uint256 m; for (uint256 i; i < n; i += 2) t[m++] = i + 1 < n ? _pair(t[i], t[i + 1]) : t[i]; n = m; }
        if (t[0] != rootOf[from]) revert NotOnList();
        p.out = p.size; p.state = State.Empty; units[from] = p;
    }
    function sell(bytes32 k) external {
        Info memory m = _me(); if (m.role != Role.Pharmacy) revert NotAllowed();
        Unit memory u = units[k];
        if (u.state != State.Held || u.level != Level.Pack) revert WrongState();
        if (u.holder != m.no || _barred(u)) revert NotAllowed();
        u.state = State.Sold; units[k] = u;
        emit Sold(k);
    }

    // ---- Recall ----
    /// Recalls a batch. The rule applies at once to every unit of that batch, also to packs taken out later.
    function recall(uint32 maker, uint48 batch, bytes32 reasonHash) external {
        Info memory m = _me(); if (m.no != maker && m.role != Role.Regulator) revert NotAllowed();
        if (batch == 0) revert WrongState();
        recalled[maker][batch] = true; emit Recalled(maker, batch, reasonHash);
    }
    /// Stops a closed mixed pallet that still holds an item of a recalled batch. It is free again when that item has been taken out.
    function stop(bytes32 unit, Item calldata it, bytes32[] calldata proof) external {
        Info memory m = _me(); Unit memory p = units[unit]; uint32 maker = p.maker;
        if (p.state != State.Held && p.state != State.InTransit) revert WrongState();
        if (m.no != maker && m.role != Role.Regulator) revert NotAllowed();
        _check(rootOf[unit], p.batch, it, proof); bytes32 k = keyOf(maker, it.label);
        if (p.batch != 0 || !recalled[maker][it.batch] || units[k].state != State.None || stoppedIn[unit][k]) revert WrongState();
        stoppedIn[unit][k] = true; ++p.stops; units[unit] = p; emit Stopped(unit, k);
    }
    function _barred(Unit memory u) internal view returns (bool) { return u.stops != 0 || recalled[u.maker][u.batch]; }

    // ---- Packing list ----
    function _check(bytes32 root, uint48 batch, Item calldata it, bytes32[] calldata proof) internal pure {
        if (root == 0 || it.batch == 0 || (batch != 0 && it.batch != batch)) revert NotOnList();
        bytes32 h = _leaf(it.label, it.root, it.size, it.batch);
        for (uint256 i; i < proof.length; ++i) h = _pair(h, proof[i]);
        if (h != root) revert NotOnList();
    }
    function _leaf(bytes32 label, bytes32 root, uint16 size, uint48 batch) internal pure returns (bytes32 h) {
        h = keccak256(abi.encode(label, root, size, batch)); assembly { mstore(0, h) h := keccak256(0, 32) }      // leaves are hashed twice
    }
    function _pair(bytes32 a, bytes32 b) internal pure returns (bytes32 h) {
        if (b < a) (a, b) = (b, a); assembly { mstore(0, a) mstore(32, b) h := keccak256(0, 64) }
    }

    // ---- Queries ----
    function getUnit(bytes32 k) external view returns (UnitView memory) { Unit memory u = units[k]; return UnitView(member[u.holder], member[u.receiver], u.maker, u.deadline, u.batch, u.state, u.level, u.size, u.out, u.stops, rootOf[k]); }
    function isBarred(bytes32 k) external view returns (bool) { return _barred(units[k]); }
}
