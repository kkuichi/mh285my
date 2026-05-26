# General Pattern Criteria

## Criteria
- points: 1.5 | description: Instance fields are properly encapsulated and are not unnecessarily exposed.
- points: 1.5 | description: Required constructors or initialization logic correctly initialize mandatory fields and collections.
- points: 1.5 | description: All required interface or abstract methods are implemented with correct signatures.
- points: 1.5 | description: Implemented methods obey the semantic contract of the interface or abstraction they belong to.
- points: 1.0 | description: The solution uses clear object-oriented structure appropriate for the assigned task.

## Penalties
- points: -1.0 | description: A class exposes internal state through non-private fields without a clear reason.
- points: -1.0 | description: Required constructors or initialization logic are missing or leave required fields uninitialized.
- points: -1.0 | description: A required interface or abstract method is missing or has an incorrect signature.
- points: -1.0 | description: A method violates the contract of the interface or abstraction it is meant to implement.
- points: -0.5 | description: The class design is inconsistent with basic object-oriented encapsulation or responsibility separation.
