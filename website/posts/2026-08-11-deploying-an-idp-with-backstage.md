---
tags:
  - Platform Engineering
  - Backstage
  - IDP
date: 2026-08-11
categories:
  - Project
  - Tech
---

# Deploying an IDP with Backstage

## What is an IDP exactly?

Let's start with some definitions, after all, this whole blog post will talk about
IDPs, which are quite a recent concept.

An IDP stands for "Internal Developer Portal", it's supposed to be a developer's
homepage, and has several responsabilities:

- self-serving to make new services, database migrations or other code-related things
- service documentation
- service catalogging: which services communicate with which, are they up to the company's standards etc
- hosting tooling a developer might need

To achieve this, Spotify developed the Backstage framework, a framework entirely dedicated
to making IDPs quickly.

## Backstage: the good, the bad and the ugly

Backstage is a great idea in theory: providing the tools a platform engineer needs
to build an IDP. It has most of the foundation right:

- ready-made integrations with github / gitlab to handle SSO and scraping the repositories
- integrated documentation based on `mkdocs`
- an entity catalog
- templating to self-serve services
- a thriving plugins ecosystem

In that sense, it's a great base. One thing to keep in mind though is that backstage is not
a ready-made app that you can configure and be done with. Backstage is a _framework_. You
need at least some proficiency in typescript or javascript to integrate it in your
workflows.

The bad things though is that your "getting started" build of backstage will not
provide you with a developer portal from the get go. You'll need to put in the work
in order to have it start providing actual value. For starters:

- You have to add a `catalog-info.yaml` file at the root of each repository you might want to
  surface in the software catalog
- The backstage entity system is not for everyone, and it takes some getting used to
  to map your infrastructure / services into backstage entities. It is designed to be
  very flexible, and be used in so many use cases that you can easily get lost in the details
- Out of the box, backstage is barebones: you need extensive configuration to make the
  existing integrations work. It is not uncommon to have 400 or so lines in the `app-config.yaml`
  file to configure the different integrations and plugins.
- The system is very modular, but you always have the choice: make a new plugin to add a feature,
  or add the feature directly in the app itself. The former is almost always better,
  but it's up to the developer's discipline to stick to the convention. With the new
  frontend system in backstage, hopefully it will make this less of a pain point.

## The quickstart

Backstage offers a nice quickstart page, that sets up a new backstage project. You can actually get
started with a single `npx @backstage/create-app@latest` which gets you up and running.

You'll have just the default backstage setup, to that you will need to add plugins to get
your desired functionnality.

## The plugin system

Backstage itself is just a core with a collection of plugins around. There are "core plugins" obviously,
like the Software catalog, software templates, tech docs, kubernetes integration and search.
But backstage's strength (and weaknesses) lies in its community. There are hundreds of plugins to
choose from, to integrate with AWS, Datadog, Grafana, GCP, HCP Terraform... The list is honestly too
long to enumerate in its entirety, and give the speed at which backstage develops, it would be outdated
by the time anyone reads these words. Instead, I'll just give a few of my favorites:

- [Keycloak Plugin by RedHat](https://github.com/backstage/community-plugins/blob/main/workspaces/keycloak/plugins/catalog-backend-module-keycloak/README.md)
- [Backstage OPA Plugin by Parsifal-M](https://github.com/Parsifal-M/backstage-opa-plugins/blob/main/plugins/permission-backend-module-opa-wrapper/README.md)
- [Backstage TODO plugin by Spotify](https://github.com/backstage/community-plugins/tree/main/workspaces/todo/plugins/todo)
- [PagerDuty plugin by PagerDuty](https://pagerduty.github.io/backstage-plugin-docs/index.html)
- [Manage](https://github.com/backstage/community-plugins/blob/main/workspaces/manage/plugins/manage/README.md)
- [EndOfLife](https://github.com/dweber019/backstage-plugins/tree/main/plugins/endoflife)
- [TechInsights by RoadieHQ](https://roadie.io/backstage/plugins/tech-insights/)
- [Scaffolder Utility Actions by RoadieHQ](https://roadie.io/backstage/plugins/scaffolder-utility-actions/)
- [Toolbox by drodil](https://github.com/drodil/backstage-plugin-toolbox/blob/main/docs/index.md#installation)
- [Should I Deploy Today](https://github.com/NandoRFS/backstage-plugin-should-i-deploy)

I mentioned that plugins may be one of backstage's weaknesses, and by that I mean that the ecosystem is young, many
plugins end up not being maintained for very long, even amongst some of my favorites, some have not been updated in
2-3 years. A striking example is with the DORA metrics plugins. Lots of plugins implement that feature, because it's
a desired feature in an IDP, yet there are a lot of different implementations, no standard, and no consensus as to how
the DORA metrics should be computed.

## Extending backstage

There are plenty of existing open source plugins, but a lot of backstage's functionnality and use will come
from in-house plugin development. Fortunately, the backstage CLI provides templates for most plugin types,
whether it's for the frontend, backend, another plugin's extensions... Scaffolding a new plugin is done
in a single `yarn` call, then you can start development.

It's a great experience actually, because you actually are _forced_, by the framework, to split your
responsabilities by feature, following CLEAN / hexagonal architecture principles.

Every change you make on backstage should actually be a plugin, whether it's then made open-source is
up to you, but that way, it's trivially easy to make a change or upgrade the framework without
breaking everything. At worst, your custom plugin won't work, but the backstage "base" itself will still
be the same as the upstream one.

I've developed some plugins myself, including:

- A plugin to re-implement `privatebin` inside the backstage framework
- A plugin to ingest GCP resources as backstage Resource entities
- A plugin to track the percentage of repositories in an org that were onboarded onto the IDP
- A plugin to add Bruno API test reports to an entity
- Plugins to add features (new fact retrievers) to the Tech insights plugin

## Conclusion

Building an IDP is a great way to centralize tooling for a team of developers. It takes
time and effort to do, and to maintain. The common wisdom is that it takes a dedicated team of 4-5
to maintain an IDP, though in the age of AI, and being pure typescript, this number can be reduced to 1-2
full time people depending on the needs of the dev/manager teams.

Backstage, as an IDP framework is honestly the only option right now. It has a thriving community,
is a CNCF incubating project, is free and open source software and has massive companies behind it
(RedHat/IBM, Zalando, Spotify, SoundCloud, Trivago, AWS...), as well as a stable monthly release
cycle.

In the end, Backstage is worth it for teams with the operational maturity to start thinking about IDPs.
For the others, it's probably not even a concept worth exploring. All of the other solutions (Cortex, port)
are overly expensive. Most people overestimate the operational complexity of maintaining Backstage,
depending on the average DevOps salary in your location, and their know-how, along with AI help,
backstage can be maintained pretty easily, and vastly outperform SaaS alternatives.