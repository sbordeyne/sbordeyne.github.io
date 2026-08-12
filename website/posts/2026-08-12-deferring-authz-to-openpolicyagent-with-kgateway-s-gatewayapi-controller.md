---
tags:
  - AuthZ
  - OPA
  - GatewayAPI
  - Kubernetes

date: 2026-08-12
categories:
  - Kubernetes
  - Tech

---

# Deferring AuthZ to OpenPolicyAgent with kgateway's GatewayAPI controller

The GatewayAPI spec is pretty recent in the kubernetes world. It's only really matured in the past year or so,
with the deprecation of the `nginx-ingress` project. The standard is great, but a lot of implementations
leave a lot of room for improvement. Between all of the Gateway controller choices, only 3 of them warrant
a closer look: `kgateway`, `traefik` and `envoy gateway`. Today, we'll take a closer look at one of
kgateway's feature: exposing Envoy's ExtAuth filter.

## The setup

In order to set it all up, there are some dependencies, the minimum being:

- A service that can generate JWTs
- A service to protect with authorization policies
- Kgateway, and a gateway data plane
- OpenPolicyAgent

This is the bare minimum. If you want, I made a project demoing this at <https://github.com/sbordeyne/kube-extauth-demo>

## How it works

Let's start with a pretty basic sequence diagram:

```mermaid
sequenceDiagram
    actor C as Client
    participant G as kgateway (Envoy)
    participant O as OpenPolicyAgent<br/>(ext_authz gRPC :9191)
    participant B as sample-api (Backend)

    C->>G: HTTP request<br/>(Authorization: Bearer JWT)
    Note over G: TrafficPolicy api-extauth<br/>-> GatewayExtension opa-envoy
    G->>O: CheckRequest (gRPC ext_authz)<br/>method, path, headers, body
    Note over O: policy envoy/authz/allow<br/>verify RS256 sig, exp, issuer,<br/>match scopes vs endpoint

    alt authorized (allow = true)
        O-->>G: CheckResponse OK (200)
        G->>B: forward request
        B-->>G: 200 response
        G-->>C: 200 response
    else not authorized (allow = false)
        O-->>G: CheckResponse Denied (403)
        Note over G: backend never reached
        G-->>C: 403 Forbidden
    end
```

The idea is that every request will be checked using an OPA rego policy against
parameters present in the request in order to make an allow/deny decision.

## Deploying a gateway

I'm assuming you can install kgateway on your own. For this to work, you'll need
a `Gateway`, `GatewayExtension` and a `TrafficPolicy`.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: gateway
spec:
  gatewayClassName: kgateway
  listeners:
    - name: api-demo-localhost-http
      hostname: api.demo.localhost
      protocol: HTTP
      port: 80
      allowedRoutes:
        namespaces:
          from: All
```

This gateway only has a single listener, but more can be added. The ExtAuth filter
will be bound to a single listener, meaning a whole hostname will be protected.
You'll need to add more listeners to the `TrafficPolicy` if you want to protect
more hostnames, or you'll have to resort to bind the `TrafficPolicy` at the `HTTPRoute`/`GRPCRoute` level
if you need something more granular.

You'll then need to deploy a `GatewayExtension` to define the ExtAuth filter:

```yaml
apiVersion: gateway.kgateway.dev/v1alpha1
kind: GatewayExtension
metadata:
  name: opa-envoy
spec:
  type: ExtAuth
  extAuth:
    grpcService:
      backendRef:
        name: open-policy-agent
        port: 9191
        namespace: open-policy-agent
```

In this example, opa is deployed in the `open-policy-agent` namespace, and has an
`open-policy-agent` kubernetes `Service` to expose the pods with.

!!!NOTE
    OpenPolicyAgent exposes a gRPC server, but if you want to use something else,
    or define your own extauth service, you can, kgateway supports httpService as
    well, for extauth processing.

Then, you'll need a `TrafficPolicy`, to bind the `GatewayExtension` to the correct
`Listener` in the `Gateway` resource:

```yaml
apiVersion: gateway.kgateway.dev/v1alpha1
kind: TrafficPolicy
metadata:
  name: api-extauth
spec:
  targetRefs:
    - group: gateway.networking.k8s.io
      kind: Gateway
      name: gateway
      sectionName: api-demo-localhost-http
  extAuth:
    extensionRef:
      name: opa-envoy
```

## Deploying Open Policy Agent

On its own, OPA already has a great example on how to use it for ExtAuth (for istio/gloo/envoy gateway).

!!!INFO
    Gloo used to be the name of the project that is now kgateway

To deploy it, you just have to:

- create a `Deployment` for OPA
- configure OPA to enable the built-in envoy extauth gRPC server
- add a `Service` to expose the gRPC server
- add a `ReferenceGrant` if the gateway is in another namespace.

For reference, here are basic resources to deploy OPA:

=== "`ReferenceGrant`"

    ```yaml
    apiVersion: gateway.networking.k8s.io/v1beta1
    kind: ReferenceGrant
    metadata:
      name: opa-envoy-extauth
    spec:
      from:
        - group: gateway.kgateway.dev
          kind: GatewayExtension
          namespace: gateway
      to:
        - group: ""
          kind: Service
          name: open-policy-agent
    ```

=== "`Deployment`"

    ```yaml
    apiVersion: apps/v1
    kind: Deployment
    metadata:
      name: open-policy-agent
    spec:
      selector:
        matchLabels:
          app.kubernetes.io/instance: open-policy-agent
      strategy:
        rollingUpdate:
          maxSurge: 25%
          maxUnavailable: 25%
        type: RollingUpdate
      template:
        metadata:
          labels:
            app.kubernetes.io/instance: open-policy-agent
        spec:
          serviceAccountName: open-policy-agent
          containers:
            - name: open-policy-agent
              image: openpolicyagent/opa:1.18.2-envoy-static
              imagePullPolicy: Always
              args:
                - run
                - "--server"
                - "--addr=0.0.0.0:8181"
                - "--diagnostic-addr=0.0.0.0:8282"
                - "--log-format=json"
                - "--config-file=/config/opa-envoy.yaml"
                - "--watch"
                - /policies/authz/policy.rego
              resources:
                requests:
                  cpu: 100m
                  memory: 100Mi
                limits:
                  cpu: 200m
                  memory: 200Mi
              env:
                - name: RS256_CERT
                  valueFrom:
                    configMapKeyRef:
                      name: opa-envoy-config
                      key: rs256.pem
              livenessProbe:
                httpGet:
                  path: /health?plugins
                  port: diag
                initialDelaySeconds: 5
                timeoutSeconds: 5
                successThreshold: 1
                failureThreshold: 3
                periodSeconds: 10
              readinessProbe:
                httpGet:
                  path: /health?plugins
                  port: diag
                initialDelaySeconds: 5
                timeoutSeconds: 2
                successThreshold: 1
                failureThreshold: 3
                periodSeconds: 10
              ports:
                - containerPort: 8181
                  name: http
                - containerPort: 9191
                  name: grpc
                - containerPort: 8282
                  name: diag
              volumeMounts:
                - name: policies
                  mountPath: /policies/authz
                  readOnly: true
                - name: config
                  mountPath: /config
                  readOnly: true
          volumes:
            - name: policies
              configMap:
                name: opa-policies
            - name: config
              configMap:
                name: opa-envoy-config
          restartPolicy: Always
    ```

=== "`Service`"

    ```yaml
    apiVersion: v1
    kind: Service
    metadata:
      name: open-policy-agent
    spec:
      type: ClusterIP
      selector:
        app.kubernetes.io/instance: open-policy-agent
      ports:
        - name: http
          port: 8181
          targetPort: 8181
        - name: grpc
          port: 9191
          targetPort: 9191
          appProtocol: kubernetes.io/h2c
        - name: diag
          port: 8282
          targetPort: 8282
    ```

=== "`ConfigMap`"

    ```yaml
    apiVersion: v1
    kind: ConfigMap
    metadata:
      name: opa-envoy-config
    data:
      opa-envoy.yaml: |
        plugins:
          envoy_ext_authz_grpc:
            addr: :9191
            path: envoy/authz/allow
            enable-reflection: true
        decision_logs:
          console: true
    ```

This minimal setup includes a few things worth noting. For starters, it uses the
OPA image bundling the envoy extauth plugin. This is required for the next steps.

Then it also includes a way for us to add an `RS256` private key as an environment
variable, that OPA can use to verify that the JWTs it handles are signed by the
correct authority. If you're using a different authz method, then that can be skipped.

## Writing a policy

Rego takes a little getting used to, but the gist of it is:

- You start with a default value for the `allow` variable. Technically, that variable
  can be named whatever you want, but by convention (and for readability) it is named `allow`
  and it's a boolean
- You then mutate `allow` by adding conditions that will change it to `true` if the conditions are true
- You can AND / OR conditions together

Any decent rego policy will at least check:

- That the token used has not expired
- That the token used is valid (i.e. the issuer is correct)
- That the "public" routes are accessible without authorization

Then, it's up to you to implement your authorization. You can use Rego to make HTTP calls to other services
(to delegate part of the autorization decision to a third party for instance), validate JWTs with JWKs, validate
routes with regexps, validate network CIDRs and more.

You can even use OPA to mutate the request in-flight:

```rego
result["allowed"] := allow
result["headers"] := headers
result["response_headers_to_add"] := response_headers_to_add
result["request_headers_to_remove"] := request_headers_to_remove
result["body"] := body
result["http_status"] := status_code
result["dynamic_metadata"] := dynamic_metadata
result["query_parameters_to_remove"] := query_parameters_to_remove
result["query_parameters_to_set"] = query_parameters_to_set
```

This above is the full JSON the envoy extauth filter expects. Each field is pretty self-explanatory as well.
This can be useful so that we can

- Change the Status code of the response if a `403 FORBIDDEN` is not appropriate (expired token for instance)
- Set a response body when authorization is denied for a nicer UX in the frontend
- Add / Remove headers in the request to inject information OPA has (i.e. a user ID it may have gotten from the JWT)

## Conclusion

Who is this setup for? Honestly, everyone should use this, the only time it _doesn't_ make sense is
when you're still running a monolith. Any distributed architecture will benefit from a centralized
authorization decision. It makes the app more resilient, bugs easier to surface.

Delegating your authorization decision at the gateway-level also removes a critical service
from many people's critical path. Before, all requests were either routed to a central
gateway-like service that also did the authorization decision, or each service performed its
own AuthZ checks, leading to many errors.

Now, with the GatewayAPI, and OPA's Envoy ExtAuth plugin, it's easy to delegate the decision
to a simple Rego policy that can be versionned, and deployed independantly from the rest. Your
developers thus don't even have to think about authorization anymore, or have weird in-betweens
between their microservice and the user.

OPA's rego language is also designed around being easily auditable, even by non-technical people,
meaning that a QA engineer or a Product Owner could spot a faulty policy even without all of the
technical background this blog post expects.