# Project flow

This document explains what PackRoot is, how the code works, what was tried, and what was found. No earlier knowledge of blockchains is needed. The numbers come from the files in [`results/`](../results).

**Contents:** [1. The problem](#1-the-problem) · [2. The idea](#2-the-idea) · [3. The work from start to end](#3-the-work-from-start-to-end) · [4. How a shipment runs through the code](#4-how-a-shipment-runs-through-the-code) · [5. Which file does what](#5-which-file-does-what) · [6. What was tried and what was found](#6-what-was-tried-and-what-was-found) · [7. What did not work or had to be changed](#7-what-did-not-work-or-had-to-be-changed) · [8. Limits and next steps](#8-limits-and-next-steps)

## 1. The problem

A blockchain is a shared record book. A copy is kept on several computers, called nodes, and a new entry is accepted only after the nodes have agreed on it. It can be used to record who holds a medicine at any time.

Medicines are identified by the **pack**, but they are moved in **cartons** and **boxes**. A box of 48 cartons with 24 packs holds 1,152 packs. If every pack has its own record, 1,152 records are changed when the box is sent and again when it is received, although only one box has been moved.

Three questions were asked:

1. How can the ledger make sure that a pack taken out of a box really belongs to it, and that it is taken out only once?
2. How can late goods and recalled batches be handled when the packs in a closed box have no records of their own?
3. When does this way of recording need less work than one record per pack, and when does it need more?

## 2. The idea

The complete packing list of a box is condensed into one short value, called the **root**. Only this value is stored on the ledger. The box is then moved with one record. A carton or pack receives its own record when it is taken out.

```mermaid
flowchart BT
    P1[Pack 1] --> C1[Root of carton 1]
    P2[Pack 2] --> C1
    P3[Pack 3] --> C2[Root of carton 2]
    P4[Pack 4] --> C2
    C1 --> B[Root of the box<br/>stored on the ledger]
    C2 --> B
```

If any pack on the list is changed, added or removed, a different root is obtained. When an item is taken out, the client program supplies a few values, called a proof. The contract computes the root again and compares it with the stored one.

## 3. The work from start to end

```mermaid
flowchart TD
    A[Rules for packs, cartons and boxes] --> B[Smart contract]
    B --> C{Random tests:<br/>same answers as a<br/>separate record?}
    C -- no --> B
    C -- yes --> D[19 errors added on purpose:<br/>are they noticed?]
    D --> E[Gas measured for each step<br/>and for complete boxes]
    E --> F[Cost formula:<br/>when does grouping pay?]
    F --> G[Tests on running Besu networks:<br/>time, delay, node failure, load, queries]
    H[Public data:<br/>packing sizes, orders, shipment paths] --> I[Savings for<br/>reported shipments]
    F --> I
    G --> J[Results for the paper]
    I --> J
```

*Gas* is the unit in which the computing and storage work of a transaction is counted on Ethereum-type ledgers. The gas price was zero in all tests, so gas is used only as a measure of work.

## 4. How a shipment runs through the code

All steps are functions of [`src/MedicineChain.sol`](../src/MedicineChain.sol).

```mermaid
sequenceDiagram
    participant M as Manufacturer
    participant L as Ledger (contract)
    participant D as Distributor
    participant P as Pharmacy
    M->>L: register (box, root, batch)
    M->>L: ship (to distributor, deadline)
    D->>L: receiveUnit (before the deadline)
    D->>L: takeOut (carton, proof)
    L-->>L: root is computed again and compared
    D->>L: ship (carton to pharmacy, deadline)
    P->>L: receiveUnit
    P->>L: openAll (list of all packs)
    L-->>L: one record for each pack is created
    P->>L: sell (pack)
```

The states of a unit (pack, carton or box):

```mermaid
stateDiagram-v2
    [*] --> Held: register or take out
    Held --> InTransit: ship
    InTransit --> Held: receive, before the deadline
    InTransit --> Held: return, from the deadline on
    Held --> Empty: last item taken out
    Held --> Sold: sell (packs only)
```

| Function | What it does | Who may call it |
|---|---|---|
| `setParticipants` | Enters partners and their roles | Administrator |
| `register`, `registerPacks` | Records a unit, or many single packs | Manufacturer |
| `ship`, `shipMany` | Names the receiver and a deadline | Holder |
| `receiveUnit`, `receiveMany` | Confirms the arrival before the deadline | Named receiver |
| `takeBack` | Closes a shipment that was not received in time | Holder |
| `takeOut` | Takes out one carton or pack with a proof | Holder |
| `openAll` | Opens a complete carton with its list | Holder |
| `sell` | Closes the record of a pack | Pharmacy |
| `recall` | Marks a batch. The rule also covers packs taken out later | Its manufacturer, regulator |
| `stop` | Stops a closed box with several batches that contains a recalled carton | Its manufacturer, regulator |
| `setBlocked` | Blocks or unblocks a partner | Regulator |

## 5. Which file does what

```mermaid
flowchart LR
    subgraph Contracts
        S1[MedicineChain.sol<br/>PackRoot]
        S2[Linked.sol<br/>flat and linked design]
        S3[Tokens.sol<br/>token systems]
    end
    subgraph Tests
        T1[MedicineChain.t.sol<br/>random tests]
        T2[Gas.t.sol, Single.t.sol<br/>gas]
        T3[Tokens.t.sol]
        T4[faults.py]
    end
    subgraph Network
        N1[medicine.py<br/>time]
        N2[conditions.py<br/>line delay, seven nodes]
        N3[more.py<br/>failure, load, queries]
    end
    S1 --> T1
    S1 --> T4
    S1 --> T2
    S2 --> T2
    S3 --> T3
    S2 --> N1
    S2 --> N2
    S2 --> N3
    T1 --> R[(results/)]
    T2 --> R
    T3 --> R
    T4 --> R
    N1 --> R
    N2 --> R
    N3 --> R
    X[data_tools/<br/>public data] --> R
```

`Linked.sol` contains all functions of `MedicineChain.sol` as well. One installed contract can therefore be used for all three designs on a network. In `bench/`, `net.py` starts and stops a Besu network, and `lib.py` prepares, signs and sends the transactions.

The commands for each test are listed in the [README](../README.md#running-the-tests).

## 6. What was tried and what was found

**Three designs were built under the same rules**, so that the comparison is fair:

| Design | How packs are recorded |
|---|---|
| Flat | Every pack has a record from the beginning. Up to 192 packs are handled in one transaction |
| Linked | Every pack and carton has a record that names the package around it. Only the record of the box is changed during a shipment |
| PackRoot | Only the box is recorded. The other records are created when items are taken out |

| What was tried | What was found |
|---|---|
| 90,000 random calls, compared with a separate record | No difference |
| 19 errors added to copies of the contract | All 19 detected |
| Box of 1,152 packs, three handovers, all cartons opened as a whole | 40.3 million gas: 65% less than flat, 20% less than linked |
| The same box, never handed over | 18% **more** gas than flat |
| The same box, all packs taken out one by one | 39% **more** gas than flat for one handover, 4% less for two, 26% less for three |
| Systems with standard tokens, three handovers | PackRoot needs 40% less gas than ERC-721 and 69% less than ERC-1155 with one number per pack |
| 5,760 packs through two handovers on four nodes | 3.9 s until the last receipt, compared with 9.4 s (linked) and 12.9 s (flat) |
| Added line delay, seven nodes | Gas unchanged. PackRoot had the lowest median time in every case |
| 20 shipments in a row, 115,200 packs | No loss of speed |
| One of four nodes stopped and started again | All transactions confirmed. The node caught up in 12 to 15 s |
| Two of four nodes stopped | No new block until they were back, as the protocol requires. Nothing lost |
| Rising load, moving boxes | Up to 284 transactions per second with 4 nodes and 153 with 7 |
| History of a pack, 102,131 events on the ledger | 46 to 53 ms for a pack from a box, 15 to 17 ms for a pack with its own record from the beginning |
| 375 million shipment paths from a public data set, cartons of 24 packs | 20% to 45% less gas for three and four handovers, 9% to 38% over all packs |

**Answers to the three questions**

1. A proof against the stored root shows that an item is on the packing list. A second record for the same item is refused.
2. Each shipment has a deadline, after which it can be closed by the sender. A recall marks the batch and not the single pack, so it also covers packs that have no record yet.
3. Grouping pays from five packs per carton for one handover and from three packs for two or three handovers, if the carton is opened as a whole. It does not pay if goods are never handed over as a group, or if all packs are taken out one by one after a short chain.

## 7. What did not work or had to be changed

These points are listed so that they do not have to be found out again.

- **Taking out packs one by one is expensive.** About 70,100 gas is needed for each pack, compared with about 30,900 when a carton of 24 is opened as a whole. For this reason, `openAll` should be used when most packs of a carton are needed.
- **One statement about counting was too general.** It was first stated that a box is empty exactly when every listed item has its own record. This fails if a label is also registered separately. The condition was corrected, and the case is kept as a test (`test_label_used_elsewhere` in `test/Single.t.sol`).
- **A long run of the flat design stopped** after 19 shipments because the computer ran out of memory. It is not used, and the long run is reported for PackRoot only.
- **Reading the history is slower with PackRoot**, because the events of the pack, the carton and the box are read one after another.
- **Boxes with several batches needed a step of their own.** The ledger does not know which batches are inside a closed mixed box. The function `stop` was added for this case.

## 8. Limits and next steps

- All nodes were run on one computer with two processor cores. Gas does not depend on this, but times and rates do.
- Only statements about goods are stored. A copied label or a wrong item in a carton has to be found by a physical check.
- The packing list is kept outside the ledger. If it is lost, a box cannot be opened until the list has been obtained again.
- Holders and movements can be read by all members of the network.
- The contract has not been audited by a third party.

Planned next steps are a trial with separate devices at several partners, the repacking of goods from different manufacturers, and the protection of confidential shipment data.
