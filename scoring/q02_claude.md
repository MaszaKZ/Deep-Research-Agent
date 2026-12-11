# Qdrant fits most small document-QA teams

For most small teams building a document question-answering product, one self-hosted **Qdrant** node is the best fit as of 10 December 2026: its open-source build ranks keyword (BM25) and dense results together, it runs as a single container, and its docs put the single-node ceiling near 100 million vectors [1][2][3]. Pick **Milvus** if you expect to outgrow one machine or already run Kubernetes; its Standalone Docker mode is a documented production option, but every server mode carries a metadata store, object storage and a write-ahead log [4]. Pick **Chroma** for prototypes and Python-embedded tools, or if you plan to pay for Chroma Cloud: self-hosted Chroma has had no built-in authentication since 1.0.0, and its ranked hybrid Search API is documented as Cloud only [5][6]. Published benchmarks do not settle which engine is faster, so the choice rests on features and operating model.

| Attribute | Chroma | Qdrant | Milvus |
|---|---|---|---|
| Deployment modes | Python in-process library, single server, distributed multi-service system, Chroma Cloud [7][6] | Single container, cluster with sharding and replication, Qdrant Edge (in-process), Qdrant Cloud [2] | Lite (Python in-process), Standalone (Docker), Distributed (Kubernetes), Zilliz Cloud [4][8] |
| External dependencies | Single node: SQLite on local disk. Distributed: storage bucket, relational database, Kubernetes [7][9] | None described; cluster consensus is built-in Raft (inferred from absence in the docs) [10] | etcd, object storage and a WAL (built-in Woodpecker by default); the Docker-script install bundles etcd and uses the local filesystem [4][11] |
| Hybrid/BM25 search in the open-source build | Ranked hybrid (RRF) Search API documented as Cloud only [6] | Yes: sparse vectors, BM25 scoring on the text index (v1.20.0), RRF and DBSF fusion [1][2] | Yes: built-in BM25 function over raw text, combined with dense search through hybrid search [12] |
| Multi-tenancy | Tenant, database, collection hierarchy [7] | One collection with a tenant-indexed payload field; shard keys for a few large tenants [13] | Database (64 by default), collection (65,536), partition (1,024 per collection) or partition key [14] |
| Horizontal scaling when self-hosted | None on a single node; only a developer setup was found for distributed mode [7][9] | Yes, operated by hand; shard count fixed at creation [10] | Yes, in Distributed mode on Kubernetes [4] |
| Security defaults | No built-in authentication since 1.0.0 [5] | Open and unencrypted by default; API keys, JWT RBAC and TLS are opt-in [15] | Authentication off by default; root password "Milvus" until changed; RBAC and TLS available [16] |
| Backup | Stop the server and copy the data directory, or export through the API (community guide, March 2024) [17] | Per-collection, per-node snapshots; S3-compatible storage supported [18] | Separate milvus-backup tool (0.6.0) [19] |
| Latest version seen and licence | 1.5.9 (5 May 2026), Apache 2.0 [20] | v1.20.3 (1 December; year 2026 inferred), Apache 2.0 [1][2] | v3.0.7 (30 November 2026), Apache 2.0 [21][8] |

## Features: Qdrant and Milvus rank keywords in the open-source build, Chroma only in its cloud

Hybrid retrieval matters for document QA: in Anthropic's 2024 test, adding BM25 to contextual embeddings cut top-20 retrieval failures from 3.7% to 2.9% [22]. What separates the three engines is native keyword ranking plus fusion.

Qdrant's open-source server stores sparse vectors and fuses result lists with Reciprocal Rank Fusion or DBSF [2]. Version 1.20.0 (22 October) added BM25 scoring directly on the full-text payload index, which removes the need for a client-side sparse encoder; the feature was about seven weeks old at the time of research and v1.20.3 still carried BM25 changes [1]. Milvus offers the more settled equivalent: a built-in BM25 function converts raw text to sparse vectors at insert and query time, and the docs recommend pairing it with dense search for RAG [12].

Chroma is the outlier. Its Search API, which performs RRF hybrid ranking, "is available in Chroma Cloud only", with local support promised for a future release [6]. The docs read do not say whether a self-hosted distributed deployment exposes it, or whether sparse indexes work on a single node as of 1.5.9. The safe reading, which is an inference and not a documented limit, is that self-hosted Chroma gives dense search plus filters and that keyword ranking has to be fused in application code.

All three can separate customers' documents (see the table). Two caveats: Qdrant advises against one collection per tenant [13], and Milvus's partition-key route claims "millions of tenants" but has no RBAC at that level [14].

## Scaling: one node covers a small corpus, and the clusters differ sharply

Chroma positions its single node for "fewer than 10 million records across a handful of collections" [7]. Qdrant's capacity guide works out about 7.3 GB of RAM, with headroom, for 1 million 768-dimension float32 vectors at replication factor 2, and gives roughly **100 million vectors** as a single-node ceiling [3]. Milvus declines to give a vector count for Standalone and asks for 8 GB of RAM minimum, 16 GB recommended [4][11]. A corpus of 10,000 documents at about ten chunks each is roughly 100,000 vectors (arithmetic on Anthropic's illustrative chunk sizes, not a measured norm) [22], so all three have ample room on one machine.

The differences appear beyond one node. Self-hosted Qdrant shards and replicates, but the operator does the work: the shard count is fixed at collection creation, the replication factor defaults to 1, and new nodes start empty [10]. The docs list resharding as Qdrant Cloud only "as of v1.13.0", yet open-source release notes up to v1.20.3 contain resharding fixes, so whether it is supported on self-hosted clusters is unconfirmed [10][1]. Milvus Distributed is built for horizontal growth (its docs claim "tens of billions of vectors", a vendor figure) and requires Kubernetes and the Milvus Operator [4]. Chroma's distributed system is open source, but its docs describe only a developer setup for self-hosting it, and a notice dated October 2026 says Chroma no longer offers its managed bring-your-own-cloud deployment [9]. By inference, growing Chroma past one node means Chroma Cloud.

## Operating effort: Qdrant asks least on one node, Milvus most in a cluster

None of the three is secure out of the box. Qdrant states that self-hosted deployments "are not secure by default"; API keys, JWT-based access control and TLS ship in the open-source build but must be switched on [15]. Milvus authentication is a configuration switch and the root user starts with the password "Milvus" [16]. Chroma removed its built-in authentication in 1.0.0 (March 2025), so an authenticating proxy is the team's job [5].

Qdrant snapshots are taken per collection and per node, restore only to the same or the next minor version, and the page read describes no built-in scheduler [18]. Milvus uses a separate tool, milvus-backup 0.6.0, whose version must form a supported pair with the server [19]. For Chroma the only procedure found is a community page from March 2024, which predates 1.0 [17].

Upgrade discipline differs most. Qdrant cannot skip minor versions, and upgrades are zero-downtime only with replication factor 2 or more and a rolling restart [23]; it shipped three minor versions between May and December 2026 [1]. Milvus maintains the 2.6 and 3.0 lines in parallel, released five 3.0.x patches between 14 October and 30 November 2026 that changed defaults and metric names, and guarantees rollback to 2.6 only until format-changing features such as Storage V3 are enabled [21]. Chroma shows the opposite risk: PyPI lists 1.5.9 (5 May 2026) as the latest release, seven months before this research, and the reason for the gap was not established [20].

No first-hand production post-mortems about running or migrating between these databases were found in two searches, so this picture comes from vendor documentation.

## Benchmarks show vendors disagreeing, and nothing about Chroma

Qdrant's benchmark page (2024 data, engine versions unstated) says Qdrant has the highest throughput and lowest latency in almost all scenarios; its authors answer "Probably, yes" when asking whether it is biased [24]. Zilliz's leaderboard (undated, read 10 December 2026) shows Milvus at 5,973 to 9,576 queries per second against Qdrant Cloud at 1,242 on 1 million 768-dimension vectors, but the Milvus rows use quantised, force-merged configurations and Qdrant's recall is higher (0.947 against about 0.919) [25]. The two contradict each other, are not like-for-like, and neither publishes a Chroma result. No independent three-way benchmark on current versions was found. Both use at least 1 million vectors, so they say little about a small product's corpus.

## Recommendation

Start with a single Qdrant container: set an API key and TLS, schedule snapshots, pin the version and upgrade one minor at a time. Choose Milvus Standalone instead if you want its longer-established BM25 or foresee a Kubernetes cluster, and budget for its dependencies and upgrade planning. Use Chroma embedded for prototypes; for production, treat it as a managed-cloud choice until ranked hybrid search and a current backup procedure are documented for self-hosting.

## Sources

[1] Qdrant releases (GitHub). https://github.com/qdrant/qdrant/releases
[2] Qdrant repository README (GitHub). https://github.com/qdrant/qdrant
[3] Qdrant documentation: Capacity planning. https://qdrant.tech/documentation/capacity-planning/
[4] Milvus documentation: Install overview. https://milvus.io/docs/install-overview.md
[5] Chroma documentation: Migration. https://docs.trychroma.com/docs/overview/migration.md
[6] Chroma documentation: Search API overview. https://docs.trychroma.com/cloud/search-api/overview.md
[7] Chroma documentation: Architecture overview. https://docs.trychroma.com/reference/architecture/overview
[8] Milvus repository README (GitHub). https://github.com/milvus-io/milvus
[9] Chroma engineering: Distributed Chroma BYOC. https://trychroma.com/engineering/distributed-chroma-byoc
[10] Qdrant documentation: Distributed deployment. https://qdrant.tech/documentation/scaling/distributed_deployment/
[11] Milvus documentation: Requirements for installing Milvus with Docker. https://milvus.io/docs/prerequisite-docker.md
[12] Milvus documentation: Full text search. https://milvus.io/docs/full-text-search.md
[13] Qdrant documentation: Multitenancy. https://qdrant.tech/documentation/manage-data/multitenancy/
[14] Milvus documentation: Multi-tenancy. https://milvus.io/docs/multi_tenancy.md
[15] Qdrant documentation: Security. https://qdrant.tech/documentation/security/
[16] Milvus documentation: Authenticate user access. https://milvus.io/docs/authenticate.md
[17] Chroma Cookbook: Backups. https://cookbook.chromadb.dev/strategies/backup/
[18] Qdrant documentation: Snapshots. https://qdrant.tech/documentation/snapshots/
[19] Milvus documentation: Milvus Backup overview. https://milvus.io/docs/milvus_backup_overview.md
[20] chromadb on PyPI. https://pypi.org/project/chromadb/
[21] Milvus documentation: Release notes. https://milvus.io/docs/release_notes.md
[22] Anthropic: Introducing Contextual Retrieval. https://www.anthropic.com/news/contextual-retrieval
[23] Qdrant documentation: Upgrades. https://qdrant.tech/documentation/upgrades/
[24] Qdrant: Vector database benchmarks. https://qdrant.tech/benchmarks/
[25] Zilliz: VectorDBBench leaderboard. https://zilliz.com/vdbbench-leaderboard
