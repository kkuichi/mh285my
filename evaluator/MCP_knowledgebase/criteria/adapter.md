# Adapter Pattern Criteria

## Criteria
- points: 2.5 | description: Adapter class implements or extends the target interface expected by the client.
- points: 2.5 | description: The adapter stores or receives an adaptee instance and uses it to fulfill client requests.
- points: 2.5 | description: Every method required by the target interface is implemented in the adapter.
- points: 2.5 | description: Each target-interface method delegates to the correct adaptee method or sequence of methods.
- points: 2.0 | description: The adapter passes required arguments correctly and returns the expected result, including any necessary value conversion.

## Penalties
- points: -2.5 | description: Adapter does not implement or extend the required target interface.
- points: -2.5 | description: One or more target-interface methods are missing from the adapter.
- points: -2.5 | description: A method delegates incorrectly, such as calling the wrong adaptee method, omitting the call, or using incorrect arguments.
- points: -2.0 | description: The adapter returns an incorrect result or fails to perform required value conversion.
- points: -1.0 | description: Client code depends on adaptee-specific details instead of interacting through the target interface.
