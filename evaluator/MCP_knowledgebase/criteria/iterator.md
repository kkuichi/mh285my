# Iterator Pattern Criteria

## Criteria
- points: 2.5 | description: Iterable collection or container provides an iterator object through an appropriate factory method such as `iterator()`.
- points: 2.5 | description: Each call to the iterator factory method returns an independent iterator with its own traversal state.
- points: 2.0 | description: `hasNext()` correctly reports whether unvisited elements remain and does not modify iterator state.
- points: 2.5 | description: `next()` returns the correct current element and advances the iterator state exactly once per call.
- points: 1.5 | description: Exhausted iteration is handled correctly, including the required behavior when `next()` is called after the last element.

## Penalties
- points: -2.0 | description: Iterator factory method is missing or does not return a proper iterator object.
- points: -1.5 | description: Multiple iterators share mutable state or the same iterator instance, causing interference between traversals.
- points: -1.5 | description: `hasNext()` returns incorrect values or changes iterator state.
- points: -2.0 | description: `next()` returns the wrong element or fails to advance the iterator correctly.
- points: -1.5 | description: Exhausted iteration is handled incorrectly, such as failing to raise or signal the required end-of-iteration condition.
