# Net Core / Netdev Module Profile

## Use

Use when the backport touches `net/`, `drivers/net/`, `include/net/`, `sk_buff` handling, NAPI, rtnl, ndo callbacks, XDP, ethtool, or unregister and teardown paths.

## High-Signal Invariants

- `sk_buff` ownership, cloning, and free paths must remain consistent
- NAPI, rtnl, RCU, and per-queue synchronization boundaries are usually semantic dependencies
- unregister and teardown changes often require paired updates across control and datapath
- ndo, ethtool, and XDP hooks are external contracts as well as internal callbacks

## Frequent Backport Traps

- helper or struct field renames hide queue-state or lifetime changes
- NAPI or XDP fixes rely on preparatory queue or budget changes
- driver-local unregister order differs from upstream generic assumptions
- same callback prototype exists in the old tree but the contract around it changed
- validation covers traffic flow but misses carrier flaps, unregister, or error rollback

## API Epoch Markers

- XDP and ndo API evolution
- NAPI state and budget handling changes
- ethtool ops and netlink contract changes
- page-pool and DMA interaction changes in networking paths

## Minimum Validation

- targeted traffic path validation for the affected fast path
- unregister or teardown validation if ndo lifecycle changed
- error-path or reset coverage if the patch touches bring-up or queue init
- at least one validation shape that exercises the relevant control-plane callback or user-visible netlink or ethtool path
