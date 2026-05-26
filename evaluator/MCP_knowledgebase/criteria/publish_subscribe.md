# Publish Subscribe Pattern Criteria

## Criteria
- points: 2.0 | description: A publisher, event bus, broker, or equivalent message-dispatching abstraction is defined for decoupled communication between senders and subscribers.
- points: 2.0 | description: Subscribers register or subscribe to specific event types, channels, or topics through the publish-subscribe mechanism.
- points: 2.5 | description: Publishers send messages through the broker or dispatching abstraction rather than calling subscribers directly.
- points: 2.5 | description: Published messages are delivered to all relevant subscribers for the corresponding topic, channel, or event type.
- points: 2.0 | description: Subscriber logic is decoupled from publisher implementation details and reacts through received events or messages.
- points: 1.5 | description: The design supports adding or removing subscribers without changing publisher code.

## Penalties
- points: -2.0 | description: Publish-subscribe abstraction is missing and publishers communicate with subscribers directly.
- points: -2.0 | description: Subscribers cannot register for topics, channels, or event types through the publish-subscribe mechanism.
- points: -2.0 | description: Published messages are not routed to the correct subscribers.
- points: -1.5 | description: Publisher is tightly coupled to concrete subscriber classes or invokes them directly.
- points: -1.5 | description: Subscriber removal or unsubscription is missing or works incorrectly.
- points: -1.0 | description: Message payload or event context delivered to subscribers is incomplete or incorrect.
