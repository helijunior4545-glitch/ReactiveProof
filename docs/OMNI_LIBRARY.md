# V2.2.2 — Official library integration
Upstream dependency: https://github.com/Reactive-Network/reactive-lib-omni/tree/3ade0dcf1d27e67e5783ef807e73a1b9e0c0cce8
Run bash omni/scripts/install-omni-lib.sh before forge build/test or preflight.
Reactor inherits AbstractReactive; Destination inherits AbstractCallback. Payments and service-provider checks are inherited; debt recovery exposed. LogRecord and callback configuration use upstream types. Prior threshold, replay and sender guards retained. Opcode assumption remains to be confirmed against actual network events. No live transaction or full protocol compatibility asserted. Dependency is upstream code, not hackathon authorship.
