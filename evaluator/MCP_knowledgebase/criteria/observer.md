# Observer Pattern Criteria

## Criteria
- points: 2.0 | description: A Subject or Observable type is defined and provides operations for registering, removing, and notifying observers.
- points: 2.0 | description: An Observer abstraction is defined with an update method or equivalent notification entry point.
- points: 2.0 | description: Concrete observers implement the Observer abstraction and can receive updates from the subject.
- points: 2.5 | description: Subject stores a collection of observers and updates all registered observers when relevant state changes.
- points: 2.0 | description: Notifications pass the required subject reference or event data needed for observers to react correctly.
- points: 1.5 | description: Registration and removal of observers work correctly without exposing the subject's internal observer collection.

## Penalties
- points: -2.0 | description: Subject or Observer abstraction is missing.
- points: -2.0 | description: Concrete observers do not implement the required Observer abstraction.
- points: -2.0 | description: Subject does not notify registered observers when its relevant state changes.
- points: -1.5 | description: Registration or removal of observers is missing or works incorrectly.
- points: -1.0 | description: Subject exposes its internal observer collection directly.
- points: -1.0 | description: Notifications do not provide the data or context observers need to react correctly.
