# Pongfi Research — Feature Reference

This document describes the public v1.0.0 feature set.

## Research inputs

Pongfi Research can start from:

- a broad industry or niche
- a product category
- a brand or specific product
- a creator or public account
- a public figure/topic
- a keyword set
- a market/region/language
- one platform or a cross-platform question

## Research modes

### Niche discovery
Builds a data-driven niche/sub-niche map from real platform terms, creator descriptions, hashtags and recurring audience language.

### Trend scan
Finds recent emerging themes, recurring terms and unusually strong content. It distinguishes raw popularity from account-relative outperformance.

### Competitor discovery
Finds representative creators, brands and accounts. Ranking should consider relevance, recent consistency, abnormal winners and audience response—not followers alone.

### Account audit
Creates a recent-content baseline, topic mix, publishing cadence and identifies exceptional vs normal posts.

### Viral breakdown
Breaks down high relative-performance posts by topic, hook/title, format, duration where available, publishing context and comment response.

### Comment mining
Clusters public comments around questions, unmet needs, objections, price/purchase concerns, tutorials requested, comparisons and missing explanations.

### Content-gap analysis
Combines demand, momentum, supply/saturation, relative performance, repeatability and user-fit to identify underserved opportunities.

### Cross-platform analysis
Compares how the same topic behaves on different platforms using platform-local normalization instead of directly comparing absolute views.

### Brand / product intelligence
Summarizes product benefits/problems as discussed publicly, recurring buying objections, comparison language, creator narratives and missing information.

### Evidence-backed ideation
Generates content opportunities only after evidence collection. Each recommendation should state its supporting signals and confidence.

## MCP integration model

Pongfi Research uses TikHub's platform-specific MCP servers dynamically:

1. Discover current platform list.
2. Initialize a platform MCP session.
3. Call `tools/list` to receive live tool schemas.
4. Search the tool catalog for the research need.
5. Call the selected tool with schema-valid arguments.
6. Save raw output before normalization and analysis.

This keeps the Skill resilient to tool catalog changes and avoids hard-coding hundreds of endpoint names.

## Included helper scripts

- `tikhub_mcp.py` — health, platform listing, tool discovery, tool listing and generic tool call
- `estimate_cost.py` — rough request-volume planning
- `normalize.py` — field mapping into a cross-platform post schema
- `score_posts.py` — engagement, view/follower and account-relative performance metrics

## Included research references

- platform-selection guidance
- research playbooks
- scoring methodology
- evidence rules
- safety/data-use boundaries

## Included templates

- research brief
- final research report

## Quality controls

- sample-first execution
- request-volume estimation before scaling
- raw evidence preservation
- separation of observed/calculated/inferred claims
- missing fields remain null
- platform-local metric normalization
- confidence reporting
- no sensitive user profiling
