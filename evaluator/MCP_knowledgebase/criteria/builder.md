# Builder Pattern Criteria

## Criteria
- points: 2.5 | description: A Builder class or equivalent builder type is defined for constructing the product object.
- points: 2.5 | description: Construction logic, including field assignment, default handling, and validation, is encapsulated in the builder rather than scattered across client code.
- points: 2.0 | description: Builder methods configure the product step by step and preserve builder state until object creation.
- points: 2.0 | description: The build method creates and returns a fully initialized product object.
- points: 1.5 | description: The final product reflects the values accumulated in the builder and applies any required defaults or validation rules.

## Penalties
- points: -2.5 | description: Builder class is missing and the object is constructed directly without a builder-based design.
- points: -2.0 | description: The build method is missing or does not return the constructed product object.
- points: -2.0 | description: Construction logic is placed in the product class or client code instead of the builder.
- points: -1.5 | description: Builder methods fail to preserve or transfer configured values into the final product.
- points: -1.0 | description: Required defaults or validation rules are missing from the builder.
