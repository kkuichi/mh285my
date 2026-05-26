# Composite Pattern Criteria

## Criteria
- points: 2.0 | description: A Component abstraction is defined and declares operations shared by both leaf and composite objects.
- points: 2.5 | description: Leaf classes implement the Component abstraction and provide a concrete implementation of the shared operation.
- points: 2.5 | description: Composite class implements the Component abstraction and maintains a collection of child components.
- points: 2.0 | description: Composite provides operations for managing children, such as adding and removing components.
- points: 2.0 | description: Composite forwards the shared operation to its children, demonstrating recursive composition.
- points: 1.0 | description: Client code can treat leaf and composite objects uniformly through Component references.

## Penalties
- points: -2.0 | description: Component abstraction is missing or does not declare the required shared operation.
- points: -2.0 | description: Composite does not maintain child components or does not implement the Component abstraction.
- points: -1.5 | description: Composite is missing child-management methods such as add or remove.
- points: -1.5 | description: Composite does not forward the shared operation to its children.
- points: -1.5 | description: Leaf class is missing or does not correctly implement the Component abstraction.
- points: -1.0 | description: Client code uses only concrete types and does not demonstrate polymorphic use of the Component abstraction.
