# PackRoot

Code and results for the paper *PackRoot: A Blockchain Framework for Pack, Carton and Box Traceability in Medicine Supply Chains*.

Medicines are identified by the pack, but they are moved in cartons and boxes. In PackRoot, a closed box is moved with **one record**. Its complete packing list is fixed by the manufacturer in one value (the root of a hash tree). A carton or pack receives its own record only when it is taken out, after the ledger has checked that it is on the list. Return after a deadline and recall of a batch follow the same rules on all levels.

The contract runs on Hyperledger Besu with the QBFT consensus protocol, which is used without any change.

**New here?** The [project flow](docs/PROJECT_FLOW.md) explains the idea, the code and all that was tried, with diagrams.

## Main results

| Question | Result |
|---|---|
| Gas for a box of 1,152 packs, three handovers, all cartons opened as a whole | 65% less than one record per pack |
| The same box, all packs taken out one by one | 39% **more** for one handover, 26% less for three |
| 5,760 packs through two handovers on four nodes, until the last receipt | 3.9 s, compared with 12.9 s (medians of five runs) |
| One of four nodes stopped and started again | all transactions confirmed in three runs |
| Two of four nodes stopped | no new block until they are back, nothing lost |
| Highest median rate for moving boxes | 284 transactions per second with 4 nodes, 153 with 7 |
| History of a pack from a box, 102,131 events on the ledger | 46 to 53 ms |

All nodes were run on one computer with two processor cores. Gas does not depend on the computer; times and rates do. A carton should be opened as a whole when most of its packs are needed.

## Folders

| Folder | Content |
|---|---|
| `docs/` | [`PROJECT_FLOW.md`](docs/PROJECT_FLOW.md): description of the work with flow diagrams |
| `src/` | `MedicineChain.sol`: PackRoot. `Linked.sol`: comparison design in which every pack has a record from the beginning; its calls for many packs are also used for the flat design. `Tokens.sol`: token systems for comparison |
| `test/` | Random tests against a separate record, gas measurements, worked example of the paper |
| `bench/` | Tests on running Besu networks |
| `data_tools/` | Scripts for the three public data sources |
| `results/` | All results, as written by the programs |

## Requirements

- [Foundry](https://github.com/foundry-rs/foundry) 1.11.0; Solidity 0.8.30 is fetched by it
- Python 3.10 or later with `pip install -r requirements.txt`
- For the network tests: Hyperledger Besu 26.12.0 and Java 25. The folder named by the variable `TOOLS` has to contain `besu-26.12.0/` and `jre/`. About 8 GB of free memory is needed
- For the token comparison: `./setup.sh` fetches OpenZeppelin Contracts 5.4.0 (needs `npm`)

## Running the tests

```sh
./setup.sh                                                        # once
forge test --match-contract "ReachTest|InvariantTest"             # 90,000 random calls
forge test --match-contract ExampleTest -vvvv                     # worked example
forge test --isolate --match-contract GasTest                     # gas of steps and complete boxes
forge test --isolate --match-contract TokensTest                  # token systems
forge test --isolate --match-contract SingleTest --match-test "test_single|test_label"
python3 faults.py                                                 # 19 errors planted one at a time

export TOOLS=/path/to/tools
cd bench
python3 medicine.py 5                                             # time for 5,760 packs, three designs
gcc -O2 -o /tmp/relay relay.c && python3 conditions.py d25 d100 n7 long
python3 more.py fault stop2 rate4 rate7 opening query             # node failure, load, queries (about 75 minutes)
```

The gas tests and network tests **append** to the files in `results/`. Move the old files away before a new run. `bench/contract.json` is the compiled `Linked.sol`, which contains all functions of `MedicineChain.sol`. The keys in `bench/` are made from fixed text and serve only for these test networks; they must never be used elsewhere.

## Where the results of the paper come from

| Paper | Program | Results |
|---|---|---|
| Section 9.1, correctness | `test/MedicineChain.t.sol`, `faults.py` | `reached.txt`, `faults.csv`, `faults_detail.txt` |
| Tables 7 and 8, gas of steps | `test/Gas.t.sol` | `steps.csv`, `many.csv`, `depth.csv`, `model.json` (fitted parts) |
| Section 9.3 and Figure 5, complete boxes | `test/Gas.t.sol`, `test/Single.t.sol` | `flows.csv`, `single.csv` |
| Section 9.4 and Figure 6, time | `bench/medicine.py` | `speed.jsonl` |
| Table 9, delays and seven nodes | `bench/conditions.py` | `conditions.jsonl` |
| Table 10, token systems | `test/Tokens.t.sol` | `tokens.csv` |
| Section 9.7, packing sizes | `data_tools/who_packaging.py`, then coding of each page | `who_packaging_sizes.csv`, `who_left_out.csv`, `who_savings.csv` |
| Section 9.8, Figure 7 and Table 12, shipments | `data_tools/` | `handovers.csv`, `packs_per_path.csv`, `real_shipments.csv`, `closed_share.csv`, `usaid.csv` |
| Section 9.9 and Figure 8, node failure | `bench/more.py` | `fault.jsonl`, `stop2.jsonl` |
| Table 13, load | `bench/more.py` | `rate.jsonl`, `opening.jsonl` |
| Table 14, queries | `bench/more.py` | `query.jsonl` |

In `flows.csv`, the columns are cartons, packs per carton, handovers, design (0 flat, 1 linked, 2 PackRoot), opening (0 closed, 1 one pack from each of five cartons, 2 all cartons opened), transactions and gas. In some result files, PackRoot is called `tree`.

## Data

No original data are stored here. They can be obtained from their sources:

- Shipment paths: A. Amico, L. Verginer and F. Schweitzer, *Tracing opioids across the US*, Scientific Data 11, 774 (2024), [doi:10.1038/s41597-024-03534-3](https://doi.org/10.1038/s41597-024-03534-3). `summarise_paths.py` and `shipment_sizes.py` read the ZIP file of the data set; `real_shipments.py shipment_summary.json` calculates the savings.
- Packing sizes: World Health Organization, [prequalified vaccines](https://extranet.who.int/prequal/vaccines/prequalified-vaccines).
- Order quantities: USAID, Supply Chain Shipment Pricing Data.

## Use of AI tools

The code was written and the tests were run with the help of a large language model (Claude, Anthropic). The packaging texts of the WHO pages were also coded with its help. The author is responsible for the content.

## Limits

This is research code. It has not been audited by a third party and should not be used with real goods without a further review.

## Licence

MIT, see `LICENSE`.
