# Visitor Pattern Criteria

## Criteria
- points: 2.0 | description: An Element abstraction is defined and declares an `accept` method for visitors.
- points: 2.0 | description: A Visitor abstraction is defined with visit methods for the relevant concrete element types.
- points: 2.5 | description: Each concrete element implements `accept` by delegating to the correct visitor method for its own type.
- points: 2.5 | description: Concrete visitors implement all required visit methods declared by the Visitor abstraction.
- points: 2.5 | description: Visit methods contain meaningful element-specific behavior, such as reading element state, producing output, or updating visitor state.
- points: 1.5 | description: The design cleanly separates operations from the element classes by placing new operations in visitor implementations.

## Penalties
- points: -2.0 | description: Element or Visitor abstraction is missing.
- points: -2.0 | description: `accept` method is missing, has the wrong signature, or delegates to the wrong visitor method.
- points: -2.0 | description: Visitor is missing one or more required visit methods for the element hierarchy.
- points: -1.5 | description: Visit methods are trivial stubs and do not provide meaningful element-specific behavior.
- points: -1.0 | description: New operations are implemented directly in element classes instead of being separated into visitors.
