# Decorator Pattern Criteria

## Criteria
- points: 2.5 | description: A component abstraction is defined and used by both concrete components and decorators.
- points: 2.5 | description: Decorator class implements or extends the same component abstraction as the wrapped object.
- points: 2.0 | description: Decorator stores a wrapped component instance and delegates standard behavior to it.
- points: 2.5 | description: Decorator adds, modifies, or extends behavior for at least one operation rather than only forwarding calls unchanged.
- points: 1.5 | description: Decorators can be used transparently anywhere a component is expected.

## Penalties
- points: -2.0 | description: Decorator does not implement the same component abstraction as the wrapped component.
- points: -2.0 | description: Decorator does not wrap and delegate to a component instance.
- points: -1.5 | description: Decorator adds no new behavior and only forwards all calls unchanged.
- points: -1.0 | description: Decorator depends directly on a concrete component type instead of the component abstraction.
- points: -1.0 | description: Decorator accesses or mutates the wrapped component's internal state directly, violating encapsulation.
