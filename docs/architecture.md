# Architecture

```mermaid
flowchart LR
  A[ASCII synthetic map] --> B[Bounded validation]
  B --> C[Immutable weighted grid]
  C --> D[Cardinal neighbor and cost contract]
  D --> E[CLI map inspection]
```

Coordinates are zero-based (row, column). The start and goal are distinct
passable cells. Each transition is cardinal, in bounds and cannot enter an
obstacle; entering a regular cell costs 1 and entering higher-cost terrain
costs 3. The start is not charged. This is a discrete research abstraction:
it does not model robot geometry, dynamics, localization uncertainty or
hardware safety. Resource limits bound map dimensions and file input.
