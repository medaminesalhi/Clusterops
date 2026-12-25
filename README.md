<div align="center">

# ClusterOps

**AI-Powered Infrastructure Orchestration, Big Data & Kubernetes Platform**

Design, provision, operate and monitor distributed data and cloud-native infrastructure through a unified web interface and an MCP-enabled AI agent.

![Angular](https://img.shields.io/badge/Angular-20-DD0031?logo=angular&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-Database-47A248?logo=mongodb&logoColor=white)
![Ansible](https://img.shields.io/badge/Ansible-Automation-EE0000?logo=ansible&logoColor=white)
![Vagrant](https://img.shields.io/badge/Vagrant-Provisioning-1868F2?logo=vagrant&logoColor=white)
![Prometheus](https://img.shields.io/badge/Prometheus-Monitoring-E6522C?logo=prometheus&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-Visualization-F46800?logo=grafana&logoColor=white)

![MCP](https://img.shields.io/badge/MCP-AI%20Agent-333333)
![Proxmox](https://img.shields.io/badge/Proxmox-VE-E57000?logo=proxmox&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-Orchestration-326CE5?logo=kubernetes&logoColor=white)

[Overview](#overview) · [Architecture](#system-architecture) · [AI agent](#mcp-enabled-ai-agent) · [Multi-platform](#multi-platform-infrastructure) · [Deployment](#deployment-workflow) · [Monitoring](#observability) · [Getting started](#getting-started) · [API](#rest-api)

</div>

---

## Overview

**ClusterOps** is a full-stack infrastructure orchestration platform designed to simplify the lifecycle of distributed Big Data clusters. It brings together infrastructure configuration, automated virtual machine provisioning, service deployment, operational monitoring and administration within a single application.

Instead of manually preparing virtual machines, configuring SSH access, writing inventories and executing configuration scripts on individual nodes, an operator can define a cluster topology through a guided web interface. The backend transforms this configuration into Vagrant and Ansible artifacts and coordinates their execution.

The platform targets virtualized lab environments and educational or development infrastructure. Its architecture combines concepts from **Data Engineering, DevOps, Infrastructure as Code (IaC), distributed systems and observability**.

The platform has evolved beyond the original Big Data deployment workflow to include an **MCP-enabled AI agent**, **Proxmox VE integration** and **Kubernetes automation**. These extensions broaden ClusterOps into an intelligent infrastructure management platform.

> **Source availability:** The public source snapshot documents the original Vagrant/VirtualBox, Big Data and monitoring workflows. The MCP agent, Proxmox integration and Kubernetes automation are reported as developed in the local working copy and have not yet been pushed. Their exact tool contracts, deployment procedures and runtime behavior are not verified from the supplied archive. The extended architecture below is a high-level functional representation, not a verified implementation wiring diagram.

## Key capabilities

| Domain | Capabilities |
|---|---|
| AI-assisted operations | Natural-language infrastructure orchestration through an MCP-enabled agent (local extension). |
| Proxmox VE | Integration with a server virtualization environment (local extension). |
| Kubernetes | Cloud-native cluster automation, with a dedicated `ansiblek8s/` directory (local extension). |
| Infrastructure design | Define virtual machines, hostnames, IP addresses, CPU, RAM, disk requirements and network mode. |
| Pre-deployment checks | Test SSH access, inspect host resources and detect Vagrant and VirtualBox. |
| Service orchestration | Model Hadoop, Spark and Kafka topologies and validate service assignments and dependencies. |
| Automated provisioning | Generate a Vagrantfile and execute Vagrant commands through SSH and PowerShell. |
| Configuration management | Generate Ansible inventory and variables, bootstrap Ansible on the control VM and execute playbooks. |
| Deployment tracking | Follow workflow stages, component states, progress and execution logs via API polling. |
| Operational monitoring | Inspect VM state, Java processes, CPU, memory, disk and uptime; request cluster start, stop and restart. |
| Advanced observability | Provision a dedicated monitoring VM and configure Prometheus, Grafana, Node Exporter and optional Alertmanager. |
| Administration | Manage user approval, cluster records, administrative dashboards, support tickets and notifications. |
| Traceability | Persist deployment records and technical execution traces in MongoDB and local log files. |

## System architecture

ClusterOps separates the application control plane, virtualization layer, configuration management layer and observability layer.

### Extended platform architecture

The following conceptual view includes the locally developed extensions. Dashed links denote functional relationships whose exact implementation is not available in the published snapshot.

```mermaid
flowchart TB
    U[Operator / Administrator]
    U --> UI[Angular Web Application]
    U -.-> AG[AI Agent]
    AG -.-> MCP[MCP Server / Infrastructure Tools]
    UI --> API[Flask REST API]
    MCP -.-> OPS[Infrastructure Operations]
    API --> OPS
    API --> DB[(MongoDB)]
    subgraph EXEC[Infrastructure Automation]
        OPS --> VA[Vagrant / VirtualBox]
        OPS -.-> PX[Proxmox VE]
        OPS --> AN[Ansible]
        OPS -.-> AK[Ansible Kubernetes Automation]
    end
    subgraph TARGET[Managed Environments]
        VA --> BD[Big Data Virtual Machines]
        PX -.-> VM[Proxmox Virtual Infrastructure]
        AN --> BD
        AK -.-> K8S[Kubernetes Environment]
    end
    BD --> MON[Prometheus / Grafana]
    VM -.-> MON
    K8S -.-> MON
    classDef local fill:#eaf2ff,stroke:#326ce5,color:#16355c,stroke-dasharray: 5 4
    class AG,MCP,PX,VM,AK,K8S local
```

### Original deployment architecture

This view describes the implementation available in the supplied source snapshot.

```mermaid
flowchart TB
    U[Operator / Administrator]
    UI[Angular 20 Web Application]
    API[Flask REST API]
    DB[(MongoDB)]
    LOG[(Local Logs)]

    subgraph CP[Application Control Plane]
        UI -->|HTTP / JSON + JWT| API
        API --> AUTH[Authentication and Administration]
        API --> VAL[Infrastructure and Service Validation]
        API --> ORCH[Deployment Orchestrator]
        API --> OPS[Cluster Control and Monitoring]
        AUTH --> DB
        ORCH --> DB
        ORCH --> LOG
        OPS --> DB
    end

    subgraph HOST[Windows Virtualization Host]
        SSH[OpenSSH / PowerShell]
        VAG[Vagrant]
        VB[VirtualBox]
        SSH --> VAG --> VB
        subgraph CL[Linux Virtual Machines]
            M[Control VM / Master]
            W1[Worker 1]
            W2[Worker N]
            MON[Optional Monitoring VM]
            M -->|Ansible over SSH| W1
            M -->|Ansible over SSH| W2
            M -->|Ansible over SSH| MON
        end
        VB --> M
        VB --> W1
        VB --> W2
        VB --> MON
    end

    U --> UI
    ORCH -->|Paramiko SSH| SSH
    ORCH -->|SSH / SFTP| M
    OPS -->|Vagrant and SSH| SSH
    OPS -->|Runtime checks| CL
    MON -.->|Metrics collection| M
    MON -.->|Metrics collection| W1
    MON -.->|Metrics collection| W2
```

### Architectural responsibilities

| Layer | Components | Responsibility |
|---|---|---|
| Presentation | Angular, TypeScript, RxJS | Guided deployment, dashboards, configuration forms, administration and feedback. |
| API | Flask, Flask-CORS, Flask-JWT-Extended | REST endpoints, orchestration entry points and access management. |
| Persistence | MongoDB, PyMongo | User accounts, cluster definitions, support tickets, deployment archives and notifications. |
| Orchestration | Python, Paramiko, PowerShell | Remote execution, artifact generation, state tracking and diagnostics. |
| Virtualization | Vagrant, VirtualBox | Creation and lifecycle management of Linux VMs. |
| Configuration | Ansible, YAML, Jinja2 | System preparation, role-based configuration and monitoring deployment. |
| Data platform | Hadoop / HDFS / YARN; Spark and Kafka topology models | Distributed storage, resource management, computation and event streaming. |
| Observability | Prometheus, Grafana, Node Exporter, JMX Exporter, Alertmanager | Metrics collection, visualization and alert routing configuration. |

### Design decisions

- **Separation of concerns:** routes expose API operations, while Python services implement orchestration and infrastructure logic.
- **Declarative infrastructure:** user-defined topology becomes generated Vagrant and Ansible configuration.
- **Control-node execution:** Ansible runs on the selected Linux master/control VM rather than requiring a native Ansible installation on Windows.
- **Asynchronous execution:** deployment jobs run in a background Python thread while the frontend polls for status and logs.
- **Operational isolation:** the advanced monitoring workflow adds a dedicated VM to the existing cluster.
- **Dual traceability:** user-facing deployment events and low-level command traces are recorded separately.

## Technology stack

| Technology | Version declared in source / usage |
|---|---|
| MCP | AI tool integration; local extension, version and SDK not verified |
| Proxmox VE | Virtualization integration; local extension, version not verified |
| Kubernetes | Dedicated automation; local extension, distribution/version not verified |
| Angular / Angular CLI | 20.x |
| TypeScript | 5.8.x |
| RxJS | 7.8.x |
| Flask | 3.1.1 |
| Python | 3.x; Python 3.11 recommended for local development |
| MongoDB | Version not pinned |
| Vagrant / VirtualBox / Ansible | Versions not pinned |
| Ubuntu VM box | `ubuntu/jammy64` by default |
| Java | OpenJDK 11 |
| Apache Hadoop | 3.4.3 in generated variables |
| Apache Spark | 3.5.8 in generated variables |
| Apache Kafka | 3.9.2 in generated variables |
| Prometheus | 2.53.0 |
| Node Exporter | 1.8.1 |
| JMX Exporter | 1.0.1 |
| Alertmanager | 0.27.0 |
| Grafana | Installed by monitoring role; no pinned version |

Versions describe the supplied code/configuration, not claims of successful installation or current upstream releases.

## MCP-enabled AI agent

The locally developed AI agent introduces a conversational interface to infrastructure operations. **Model Context Protocol (MCP)** provides a standardized mechanism for exposing callable tools to AI applications, allowing the agent to interact with infrastructure capabilities rather than merely answer questions about them.

The local backend screenshot confirms the presence of a `mcp_server/` directory. The project author reports that the agent covers infrastructure operations across the platform. The exact model/provider, MCP transport, exposed tools, authorization checks and supported operations must be documented from the local source before publication.

### Agent interaction model

```mermaid
sequenceDiagram
    actor User as Operator
    participant Agent as AI Agent
    participant MCP as MCP Server
    participant Ops as Infrastructure Services
    participant Infra as Managed Environment
    User->>Agent: Natural-language infrastructure request
    Agent->>MCP: Select and invoke an available tool
    MCP->>Ops: Request an infrastructure operation
    Ops->>Infra: Execute or inspect resources
    Infra-->>Ops: Operation result
    Ops-->>MCP: Structured result
    MCP-->>Agent: Tool response
    Agent-->>User: Explain outcome and status
```

*Conceptual interaction sequence; actual transport, invocation and execution paths depend on the unpublished implementation.*

### Representative operational scenarios

The following examples illustrate the intended agent experience and are not a verified list of available MCP tools:

| Example user request | Infrastructure domain |
|---|---|
| Show the current cluster status. | Operational monitoring |
| Provision a new infrastructure environment. | Infrastructure orchestration |
| Inspect virtual machines on Proxmox. | Virtualization management |
| Inspect the health of a Kubernetes cluster. | Cloud-native operations |
| Identify unhealthy services and summarize the findings. | Diagnostics and observability |

For safe operation, tool-level authorization, input validation, secret isolation, auditability and explicit confirmation for destructive or high-impact actions should be enforced. The presence of these safeguards in the local agent has not been verified.

## Multi-platform infrastructure

ClusterOps combines its original virtualization workflow with two locally developed infrastructure extensions. Proxmox and Kubernetes are complementary layers: Proxmox manages virtual infrastructure, while Kubernetes orchestrates containerized workloads.

| Environment | Role in ClusterOps | Source availability |
|---|---|---|
| Vagrant / VirtualBox | Reproducible VM-based development and Big Data infrastructure | Public snapshot |
| Proxmox VE | Virtualization infrastructure integration | Local, not yet pushed |
| Kubernetes | Kubernetes infrastructure automation | Local, not yet pushed |
| Ansible | Configuration management and deployment automation | Original roles in snapshot; Kubernetes directory visible locally |

### Proxmox VE integration

The local Proxmox extension expands the scope of ClusterOps beyond desktop virtualization to server-oriented virtualization environments. The exact connection method, authentication mechanism, VM operations, storage/network configuration and supported Proxmox versions remain to be verified from the unpublished source.

### Kubernetes automation

The local `backend/ansiblek8s/` directory indicates a dedicated Kubernetes automation component. This extension complements the existing `backend/ansible/` infrastructure automation. Cluster topology, distribution, installation method, workload management and monitoring integration must be documented after the local playbooks are available.

```mermaid
flowchart LR
    C[ClusterOps Control Plane]
    C --> A[Original Ansible Automation]
    C -.-> P[Proxmox Integration]
    C -.-> K[ansiblek8s Automation]
    A --> B[Big Data Services]
    P -.-> V[Virtual Infrastructure]
    K -.-> E[Kubernetes Environment]
    M[MCP-enabled AI Agent] -.-> C
```

*Functional overview, not a claim that Kubernetes is deployed on Proxmox or that every backend shares an identical provisioning interface.*

## Deployment workflow

The deployment interface guides the operator through connection, resource discovery, infrastructure definition, role assignment, validation and execution.

```mermaid
flowchart TD
    A[Authenticate] --> B[Configure SSH connection]
    B --> C[Test SSH access]
    C --> D[Inspect Windows host]
    D --> E[Define cluster and VM topology]
    E --> F[Assign Big Data service roles]
    F --> G[Final configuration validation]
    G --> H{Ready to deploy?}
    H -->|No| I[Review errors and warnings]
    I --> E
    H -->|Yes| J[Start deployment]
    J --> K[Prepare remote directory]
    K --> L[Generate Vagrantfile]
    L --> M[Provision VMs with Vagrant]
    M --> N[Bootstrap Ansible on control VM]
    N --> O[Run Ansible playbook]
    O --> P[Finalize workflow status]
    P --> Q[Inspect cluster health and logs]
    Q --> R[Optional advanced monitoring deployment]
```

### Execution pipeline

| Phase | Operation | Main service |
|---|---|---|
| 1. Prepare | Create `C:\cluster-deploy\<cluster-name>` on the Windows host. | `vagrant_service.py` |
| 2. Generate | Build and upload a Vagrantfile using the selected VM configuration. | `vagrant_service.py` |
| 3. Provision | Execute `vagrant up`, inspect VM state and obtain SSH configuration. | `vagrant_service.py` |
| 4. Bootstrap | Prepare SSH access, transfer Ansible files, generate inventory and install Ansible on the control VM. | `ansible_service.py`, `vm_ssh_service.py` |
| 5. Configure | Execute the main Ansible playbook to prepare systems and deploy selected services. | `ansible_service.py` |
| 6. Finalize | Record final workflow messages and update deployment state. | `deployment_service.py` |

The last phase currently records completion messages rather than performing an independent end-to-end functional test. Runtime checks and workload smoke tests are required to establish actual service health.

### Deployment sequence

```mermaid
sequenceDiagram
    actor User
    participant UI as Angular
    participant API as Flask API
    participant DB as MongoDB
    participant Host as Windows Host
    participant Master as Linux Control VM
    participant Workers as Cluster Nodes

    User->>UI: Define topology and services
    UI->>API: Validate configuration
    API-->>UI: Errors, warnings and readiness
    UI->>API: POST /api/deployment/start
    API->>DB: Insert cluster record
    API-->>UI: HTTP 202 + deployment ID
    Note over API: Background deployment thread
    API->>Host: SSH / PowerShell: write Vagrantfile
    API->>Host: vagrant up
    Host-->>API: VM provisioning result
    API->>Host: vagrant ssh-config
    Host-->>API: SSH connection parameters
    API->>Master: SSH / SFTP: upload Ansible project
    API->>Master: Bootstrap Ansible and execute site.yml
    Master->>Workers: Configure selected services over SSH
    Workers-->>Master: Task results
    Master-->>API: Playbook output and exit status
    API->>DB: Archive logs and command traces
    loop UI polling during execution
        UI->>API: GET deployment status and logs
        API->>DB: Synchronize cluster state
        API-->>UI: Progress, steps, components and logs
    end
    UI-->>User: Deployment result
```

### Generated configuration

| Artifact | Location / role |
|---|---|
| `Vagrantfile` | Windows deployment directory; describes VM names, box, network, vCPU and RAM. |
| `inventory/hosts.ini` | Generated on the backend and uploaded to the control VM; defines hosts and groups. |
| `inventory/group_vars/all.yml` | Generated topology, service flags, versions and shared variables. |
| `playbooks/site.yml` | Main configuration entry point. |
| `monitoring/site.yml` | Monitoring configuration entry point. |

The infrastructure validator also checks requested disk capacity, but the generated Vagrantfile does not explicitly resize virtual disks in this snapshot.

## Big Data topology

### Hadoop standard-mode reference topology

The following is an illustrative configuration consistent with the role model. Node names, IP addresses and resources are configurable; these are not fixed deployment results.

```mermaid
flowchart LR
    C[Client / Data Workload]
    subgraph MASTER[Master - 192.168.56.101]
        NN[HDFS NameNode]
        SNN[SecondaryNameNode]
        RM[YARN ResourceManager]
        AN[Ansible Controller]
    end
    subgraph WORKER1[Worker 1 - 192.168.56.102]
        DN1[DataNode]
        NM1[NodeManager]
    end
    subgraph WORKER2[Worker 2 - 192.168.56.103]
        DN2[DataNode]
        NM2[NodeManager]
    end
    C -->|Metadata operations| NN
    C -->|Read / write blocks| DN1
    C -->|Read / write blocks| DN2
    SNN ---|Checkpointing| NN
    NN ---|Block reports and heartbeats| DN1
    NN ---|Block reports and heartbeats| DN2
    DN1 <-->|Block replication| DN2
    C -->|Submit jobs| RM
    RM ---|Resource scheduling| NM1
    RM ---|Resource scheduling| NM2
    AN -.->|SSH| WORKER1
    AN -.->|SSH| WORKER2
```

| Example node | vCPU | RAM | Example IP | Assigned roles |
|---|---:|---:|---|---|
| `master` | 2 | 4096 MB | `192.168.56.101` | NameNode, ResourceManager, Ansible controller |
| `worker1` | 2 | 2048 MB | `192.168.56.102` | DataNode, NodeManager |
| `worker2` | 2 | 2048 MB | `192.168.56.103` | DataNode, NodeManager |
| `monitoring` (optional) | 2 | 2048 MB | `192.168.56.104` | Prometheus, Grafana, optional Alertmanager |

For a smaller lab, use a master and one worker. Allocate resources according to available host capacity, including operating system overhead.

### Supported configuration models

| Platform | Modes modeled in validation / orchestration | Role examples |
|---|---|---|
| Hadoop | Standard, High Availability (HA) | NameNode, DataNode, ResourceManager, NodeManager, active/standby roles |
| Spark | Standalone, on YARN, on Hadoop HA | Spark Master, Spark Worker; YARN-managed execution |
| Kafka | Combined, separated roles | Kafka nodes, brokers and controllers |

These are **configuration models**, not a guarantee of working HA or Spark/Kafka installation. The supplied Hadoop templates describe a single NameNode and ResourceManager; SecondaryNameNode checkpointing is not automatic failover. See the implementation matrix below.

## Observability

ClusterOps provides two complementary monitoring mechanisms.

### 1. Operational health checks

The internal `healthcare` module is the cluster-health interface, not a medical-data component. It inspects the selected cluster through Vagrant and SSH and exposes:

- Virtual machine state and accessibility.
- Java process checks using `jps`.
- CPU usage, memory usage, disk utilization and uptime.
- Cluster and service status information.
- Cluster lifecycle actions: start, stop and restart.

### 2. Advanced monitoring stack

The advanced monitoring workflow generates monitoring configuration, adds a VM to the Vagrant environment and runs dedicated Ansible roles. Prometheus collects system metrics from Node Exporter endpoints; Grafana provides the visualization layer. Optional alert routing is configured through Alertmanager.

```mermaid
flowchart LR
    subgraph NODES[Big Data Cluster Nodes]
        N1[Master: Node Exporter]
        N2[Worker 1: Node Exporter]
        N3[Worker N: Node Exporter]
        J[JMX Exporter - JVM integration required]
    end
    subgraph OBS[Dedicated Monitoring VM]
        P[Prometheus :9090]
        TS[(Time-series Storage)]
        G[Grafana :3000]
        AM[Alertmanager :9093 - optional]
        P --> TS
        G -->|PromQL queries| P
        P -.->|Alerts when rules are configured| AM
    end
    P -->|Scrape :9100| N1
    P -->|Scrape :9100| N2
    P -->|Scrape :9100| N3
    P -.->|Scrape :9404 when configured| J
    AM -.->|Configured receivers| MAIL[Email]
    AM -.->|Configured receivers| SLACK[Slack]
    OP[Operator] --> G
    OP --> P
```

### Monitoring endpoints

| Service | Default endpoint | Purpose |
|---|---|---|
| Prometheus | `http://<monitoring-ip>:9090` | Scrape targets, time-series data and PromQL. |
| Grafana | `http://<monitoring-ip>:3000` | Metrics visualization and dashboard configuration. |
| Alertmanager | `http://<monitoring-ip>:9093` | Optional alert routing. |
| Node Exporter | `http://<node-ip>:9100/metrics` | System metrics. |
| JMX Exporter | `http://<node-ip>:9404/metrics` | JVM metrics after agent attachment. |

**Integration notes:** the JMX role downloads the Java agent and writes a basic configuration, but does not inject it into individual JVM services. The Prometheus template configures scrape targets and optional Alertmanager connectivity; alert rule files are not supplied. Grafana dashboards and a Prometheus data source must be configured unless provided separately. Email and Slack receivers require valid configuration and connectivity.

Example PromQL queries to use after successful deployment:

```promql
# Target availability
up{job="node_exporter"}

# CPU utilization (%)
100 * (1 - avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])))

# Memory utilization (%)
100 * (1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)
```

## Administration and persistence

### Account lifecycle

```mermaid
stateDiagram-v2
    [*] --> Pending: Register
    Pending --> Approved: Administrator approval
    Pending --> Rejected: Administrator rejection
    Approved --> Suspended: Administrator suspension
    Suspended --> Approved: Administrator approval
    Approved --> Approved: Authenticate / use platform
```

Users register with a pending account. Approved users can authenticate and receive a JWT. The administration interface includes account management, cluster inventory, support tickets and notifications. Passwords for application accounts are hashed using bcrypt.

### Data model

The diagram represents logical MongoDB associations rather than relational database constraints.

```mermaid
erDiagram
    USERS ||--o{ CLUSTERS : owns
    USERS o|--o{ SUPPORT_TICKETS : opens
    CLUSTERS ||--o| DEPLOYMENT_RUNS : references
    DEPLOYMENT_RUNS ||--o{ DEPLOYMENT_LOG_ENTRIES : records
    DEPLOYMENT_RUNS ||--o{ DEPLOYMENT_TRACE_ENTRIES : records
    USERS o|--o{ ADMIN_NOTIFICATIONS : receives

    USERS {
        ObjectId _id PK
        string email
        string username
        string passwordHash
        string role
        string status
    }
    CLUSTERS {
        ObjectId _id PK
        string userId FK
        string deploymentId
        string name
        string status
        object infrastructure
        object services
        object runtime
    }
    DEPLOYMENT_RUNS {
        string deploymentId
        string status
        string createdAt
        string finishedAt
    }
    DEPLOYMENT_LOG_ENTRIES {
        string deploymentId
        string timestamp
        string level
        string message
    }
    DEPLOYMENT_TRACE_ENTRIES {
        string deploymentId
        string target
        string category
        string status
        string command
    }
    SUPPORT_TICKETS {
        string userId
        string subject
        string status
        string priority
    }
    ADMIN_NOTIFICATIONS {
        string userId
        string message
    }
```

### Log organization

```text
backend/logs/                    # Runtime-generated; ignored by Git
├── audit.log                    # SSH and host-check audit events
├── system.log                   # Backend-level events
├── deployments/                 # Per-deployment business logs
└── trace/                       # Technical command traces
    └── client_commands.log      # Global command execution trace
```

Deployment logs and command traces are also archived in MongoDB. Current deployment execution state is maintained in memory; cluster runtime status is synchronized when the status/log endpoints are called. Backend restarts can interrupt active jobs.

## Repository structure

```text
Clusterops-main/
├── README.md                       # This documentation
├── .gitignore
├── backend/
│   ├── app.py                      # Flask application and core endpoints
│   ├── requirements.txt            # Exported Python dependencies
│   ├── models/                     # User and deployment model files
│   ├── routes/                     # REST API blueprints
│   ├── services/
│   │   ├── auth_service.py
│   │   ├── deployment_service.py   # Orchestration pipeline
│   │   ├── deployment_state_service.py
│   │   ├── deployment_archive_service.py
│   │   ├── vagrant_service.py
│   │   ├── ansible_service.py
│   │   ├── ssh_service.py
│   │   ├── vm_ssh_service.py
│   │   ├── validation_service.py
│   │   ├── cluster_control_service.py
│   │   ├── healthcare_service.py
│   │   ├── runtime_check_service.py
│   │   ├── advanced_monitoring_service.py
│   │   └── ...                     # Administration and support services
│   ├── mcp_server/                 # Local extension: MCP server (not yet pushed)
│   ├── ansiblek8s/                 # Local extension: Kubernetes automation
│   ├── utils/                      # Security, guards, logging and helpers
│   └── ansible/
│       ├── ansible.cfg
│       ├── inventory/
│       ├── group_vars/
│       ├── playbooks/site.yml
│       ├── roles/                  # System and Hadoop configuration roles
│       └── monitoring/
│           ├── site.yml
│           └── roles/              # Monitoring stack roles
└── frontend/
    └── pfa-frontend/
        ├── angular.json
        ├── package.json
        ├── package-lock.json
        ├── public/
        └── src/app/
            ├── core/               # API services, guards and models
            ├── layout/             # Navigation and application layouts
            └── pages/              # Deployment, monitoring and admin views
```

The tree combines the published snapshot with the two additional directories visible in the local backend. Proxmox-specific file locations are not shown because the local implementation was not supplied.

## Getting started

These instructions apply to the original published workflow. Setup instructions for MCP, Proxmox and Kubernetes require the corresponding local source, dependencies and sanitized configuration examples.

### 1. Prerequisites

| Environment | Requirements |
|---|---|
| Application host | Python 3.11 (recommended), pip, Node.js 22 LTS, npm and a running MongoDB instance. |
| Virtualization host | Windows with PowerShell, OpenSSH Server, Vagrant and VirtualBox; hardware virtualization enabled. |
| Guest VMs | Linux box compatible with the included Ansible roles, SSH connectivity and internet access for dependencies. |
| Network | Backend must reach the Windows SSH server, the VM SSH endpoints and their private keys. |

The host preflight logic checks for at least **4 GB free RAM, 2 CPU cores and 20 GB free disk**, plus Vagrant and VirtualBox. These are basic validation thresholds, not recommended sizing for a full multi-platform cluster. A lab with 16–32 GB physical RAM is a more practical starting point depending on the selected VMs.

> **Important:** the VM SSH implementation reads `HostName`, `Port` and `IdentityFile` from `vagrant ssh-config` and uses them directly from the backend. Running Flask on the same Windows virtualization host is the simplest arrangement for the current implementation. For a separate remote backend, adapt the SSH transport/key handling or use appropriately configured forwarding and key access. A remote Windows connection alone does not solve this requirement.

### 2. Obtain the project

Clone the repository from its GitHub page or extract the source archive, then open its root directory.

```bash
cd Clusterops-main
```

### 3. Start MongoDB

Start an existing local MongoDB instance, or, for a local lab with Docker installed, use:

```bash
# Optional local-only database for development
docker run -d --name clusterops-mongo -p 127.0.0.1:27017:27017 -v clusterops-mongo-data:/data/db mongo:7
```

The application uses `clusterops_db` by default. MongoDB is not started by Flask. The Docker example is optional infrastructure for local testing, not a Docker deployment supplied by the repository.

### 4. Configure and start the backend

From the project root:

```bash
cd backend
python -m venv .venv
```

Activate the environment on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Or on Linux/macOS:

```bash
source .venv/bin/activate
```

Install the direct runtime dependencies imported by the backend:

```bash
python -m pip install --upgrade pip
python -m pip install Flask==3.1.1 flask-cors==6.0.0 Flask-JWT-Extended==4.7.1 pymongo python-dotenv paramiko bcrypt==4.3.0
```

The repository also contains an extensive UTF-16 `requirements.txt` exported from a broader environment. The minimal command above avoids installing unrelated ML and data science libraries. It is derived from imports, not a separately tested lockfile.

Generate a strong random JWT secret:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Create `backend/.env` with the following settings (replace the JWT placeholder):

```dotenv
MONGO_URI=mongodb://127.0.0.1:27017/
DB_NAME=clusterops_db
JWT_SECRET_KEY=replace-with-generated-random-secret

# Optional SMTP configuration (e.g. Brevo)
MAIL_SERVER=
MAIL_PORT=587
MAIL_USERNAME=
MAIL_PASSWORD=
MAIL_USE_TLS=true
MAIL_USE_SSL=false
MAIL_DEFAULT_SENDER=
```

Do not commit `.env` or SMTP credentials. When enabling mail, populate the values from your SMTP provider.

Launch the API:

```bash
python app.py
```

API address: `http://127.0.0.1:5000`

Health check:

```bash
curl http://127.0.0.1:5000/api/health
```

Expected response structure:

```json
{
  "ok": true,
  "message": "Backend running",
  "deploymentEngine": {
    "vmProvisioning": "Vagrant",
    "configurationEngine": "Ansible"
  }
}
```

This endpoint confirms the Flask process is responding; it does not test MongoDB or the infrastructure tools.

### 5. Start the frontend

Open a second terminal at the repository root:

```bash
cd frontend/pfa-frontend
npm ci
npm start
```

Open **http://localhost:4200** in a browser. Angular API services currently target `http://127.0.0.1:5000/api`. Change the corresponding service URLs if running on a different address.

For a frontend build:

```bash
npm run build
```

### 6. Initialize the first administrator

There is no administrator seed script in the supplied archive. On a local development database you control:

1. Register an account using the frontend.
2. Connect to the database through `mongosh`.
3. Promote only that account to administrator and approve it.

```javascript
use clusterops_db

db.users.updateOne(
  { email: "your-admin@example.com" },
  {
    $set: {
      role: "admin",
      status: "approved",
      approvedAt: new Date()
    }
  }
)
```

Replace the example email with the registered account. Verify that exactly one intended account was updated, then sign in through the web application. Subsequent accounts can be approved in the administration interface. For production, implement an audited administrator provisioning mechanism.

### 7. Run the infrastructure workflow

1. Restore the missing Ansible installation role(s) for the selected platform before provisioning.
2. Sign in with an approved account and enter the Windows SSH connection details.
3. Run the host preflight check and review any diagnostics.
4. Define at least two VMs, including their resources and network settings.
5. Assign Hadoop/Spark/Kafka roles as appropriate, then run final validation.
6. Start deployment, inspect the progress and logs, and verify the resulting services.
7. Open the cluster monitoring page and optionally deploy the advanced monitoring VM.

For diagnostics on the virtualization host, run the following commands in the generated cluster directory:

```powershell
Set-Location 'C:\cluster-deploy\your-cluster-name'
vagrant status
vagrant ssh-config
```

On a successfully configured control VM, inspect Ansible and Hadoop:

```bash
cd ~/cluster-ansible
~/.local/bin/ansible-playbook --version
~/.local/bin/ansible-playbook -i inventory/hosts.ini playbooks/site.yml --syntax-check
jps
/opt/hadoop/bin/hdfs dfsadmin -report
/opt/hadoop/bin/yarn node -list
```

The Hadoop commands apply only after the missing installation role has been restored and Hadoop services have been started.

## REST API

The backend uses JSON request and response payloads. Protected endpoints require an `Authorization: Bearer <access-token>` header. The table summarizes the principal routes defined in the Flask application.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/health` | Application process health. |
| POST | `/api/auth/register` | Register a pending account. |
| POST | `/api/auth/login` | Authenticate and obtain JWT. |
| POST | `/api/auth/support-request` | Submit a login support request. |
| POST | `/api/ssh/test` | Test Windows SSH connectivity. |
| POST | `/api/host/check` | Inspect virtualization host prerequisites. |
| POST | `/api/infrastructure/validate` | Validate VM topology and resource requirements. |
| POST | `/api/services/validate` | Validate platform roles and dependencies. |
| POST | `/api/validation/final` | Validate the full deployment configuration. |
| POST | `/api/deployment/start` | Start background deployment. |
| GET | `/api/deployment/{deploymentId}/status` | Read deployment progress and component states. |
| GET | `/api/deployment/{deploymentId}/logs` | Read deployment log events. |
| GET | `/api/deployment-files/{deploymentId}` | Obtain available deployment log files. |
| GET | `/api/deployment-files/{deploymentId}/deployment-log` | Download deployment log. |
| GET | `/api/deployment-files/{deploymentId}/trace-log` | Download command trace. |
| GET | `/api/dashboard/summary` | Retrieve user dashboard summary. |
| GET | `/api/healthcare/{clusterId}/page-data` | Retrieve cluster health information. |
| POST | `/api/healthcare/{clusterId}/cluster/start` | Start cluster. |
| POST | `/api/healthcare/{clusterId}/cluster/stop` | Stop cluster. |
| POST | `/api/healthcare/{clusterId}/cluster/restart` | Restart cluster. |
| GET | `/api/advanced-monitoring/{clusterId}/page-data` | Retrieve monitoring configuration and state. |
| POST | `/api/advanced-monitoring/{clusterId}/deploy` | Deploy monitoring VM and stack. |
| POST | `/api/advanced-monitoring/{clusterId}/start-vm` | Start monitoring VM. |
| POST | `/api/advanced-monitoring/{clusterId}/stop-vm` | Stop monitoring VM. |
| POST | `/api/advanced-monitoring/{clusterId}/redeploy` | Redeploy monitoring configuration. |
| GET | `/api/admin/dashboard` | Retrieve administrative dashboard. |
| GET | `/api/admin/users` | List users. |
| POST | `/api/admin/users/{userId}/approve` | Approve user account. |
| GET | `/api/admin/clusters` | List cluster records. |
| DELETE | `/api/admin/clusters/{clusterId}` | Delete cluster record. |
| POST | `/api/support/tickets` | Submit support ticket. |
| GET | `/api/admin/support` | Retrieve administrative support data. |

The healthcare and advanced-monitoring APIs also provide variants operating on the user's latest cluster. Deleting a database record should not be treated as proof that the underlying virtual machines or data have been destroyed.

## Testing and troubleshooting

### Validation checklist

The supplied repository includes Angular spec files; no end-to-end infrastructure test results are bundled. The following is a recommended acceptance checklist, not a report of tests already passed.

| Check | Expected result |
|---|---|
| Flask startup and `/api/health` | API responds successfully. |
| Registration and login | Pending accounts cannot log in until approved. |
| SSH and host checks | Target reachable; Vagrant, VirtualBox and resources detected. |
| Invalid topology | Duplicate/invalid configuration or insufficient resources produces validation errors. |
| Vagrant provisioning | Selected VMs appear in `vagrant status`. |
| Ansible syntax and execution | Playbook loads required roles and exits successfully. |
| HDFS smoke test | DataNodes visible, test file can be written and read. |
| YARN smoke test | NodeManagers registered and a small test job completes. |
| Prometheus targets | Configured exporter targets are reachable and `up` is 1. |
| Grafana | Data source configured and a metric query returns data. |
| Log export | Deployment and command traces can be retrieved. |

Frontend tests (requires a compatible local browser for Karma):

```bash
cd frontend/pfa-frontend
npm test -- --watch=false
```

### Common issues

| Symptom | Check / action |
|---|---|
| SSH connection fails | Verify OpenSSH Server, firewall, credentials, target IP and user permissions. |
| Vagrant or VBoxManage not found | Check installation and PATH in the Windows SSH session. |
| VM startup fails | Check hardware virtualization, host memory, disk space and VirtualBox compatibility. |
| VM key cannot be loaded | Confirm the backend can access the `IdentityFile` reported by Vagrant. |
| Ansible role not found | Restore the missing `hadoop`, `spark` or `kafka` role required by the selected platform. |
| Bootstrap/install fails | Verify guest internet access, repository availability and Python/pip compatibility. |
| Prometheus targets are down | Check guest IPs, exporter services, ports and firewall rules. |
| JMX endpoint unavailable | Attach the JMX Java agent to the relevant service JVM and restart the service safely. |
| Grafana has no metrics | Configure the Prometheus data source and verify targets before building dashboards. |
| User login denied | Confirm account approval, credentials and MongoDB connectivity. |
| Deployment state unavailable after restart | Current workflow state is in-memory; consult persisted logs and cluster records. |

## Security and deployment considerations

The current source is a development/lab implementation, not a hardened multi-tenant production platform.

**Existing mechanisms:** bcrypt hashing for application user passwords, JWT authentication on protected endpoints, administrative role checks on several routes, account approval and execution trace logging.

**Required before production exposure:**

- Replace the default JWT secret, disable Flask debug mode and use HTTPS with a restricted CORS policy.
- Move Windows SSH credentials and requested password-reset values out of plaintext persistence into secure credential flows; review browser session storage and redact sensitive command traces.
- Replace automatic SSH host-key acceptance with trusted host-key verification, and prefer key-based access and least-privilege accounts.
- Enforce authentication, ownership and role authorization consistently on every infrastructure, deployment, log and administration endpoint; audit duplicate admin support route registrations.
- Protect MongoDB with access controls, authentication and network isolation. Keep monitoring interfaces private or enforce authentication and TLS.
- Validate and escape all user-controlled values used in generated configuration and shell commands.
- Introduce a persistent task queue and explicit deployment recovery procedures rather than relying solely on in-process background threads.
- Review HDFS formatting tasks carefully before rerunning them on environments containing data; back up critical data and configuration first.

## Implementation status

The following matrix is based on static inspection of the supplied source archive, not live infrastructure testing.

| Feature | Source status | Notes |
|---|---|---|
| MCP-enabled AI agent | Local extension, reported implemented | `mcp_server/` visible locally; tool catalog and execution not inspected. |
| Proxmox VE integration | Local extension, reported implemented | Exact integration and operation coverage not inspected. |
| Kubernetes automation | Local extension, reported implemented | `ansiblek8s/` visible locally; playbooks and runtime not inspected. |
| Angular interface and Flask API | Present | Main pages, routing and API services included. |
| MongoDB accounts, administration, cluster records and logs | Present | Persistence and access flows implemented; security hardening required. |
| SSH checks and infrastructure validation | Present | Host preflight, resource accounting and configuration rules included. |
| Vagrant provisioning and Ansible orchestration | Present | Configuration generation and execution pipeline included. |
| Hadoop standard configuration | Partial | Templates and final configuration roles are present, but `roles/hadoop/` installation role is absent. |
| Hadoop HA | Configuration model | HA options exist; full quorum/failover configuration is not supplied. |
| Spark | Configuration model / incomplete deployment | Topology validation and variables are present, but `roles/spark/` is absent. |
| Kafka | Configuration model / incomplete deployment | Topology validation and variables are present, but `roles/kafka/` is absent. |
| Operational monitoring and lifecycle control | Present | VM and Java process checks plus cluster controls; runtime not tested here. |
| Prometheus, Grafana, Node Exporter | Playbooks present | Installation roles and target generation included. |
| JMX metrics | Partial | Agent download/configuration included; JVM injection still required. |
| Alertmanager | Partial | Installation and receiver templates included; Prometheus alert rules not supplied. |

The root `.gitignore` contains broad `hadoop/`, `spark/` and `kafka/` exclusion patterns, which may explain missing Ansible role directories. Narrow those patterns to downloaded binaries or explicitly unignore the role directories if the original role sources are available. Do not commit large installation archives or secrets.

## Roadmap

Suggested improvements for the next iteration:

- [ ] Publish the local MCP, Proxmox and Kubernetes source modules after reviewing secrets and generated files.
- [ ] Document the MCP tool catalog, supported agent actions and approval boundaries.
- [ ] Add reproducible setup guides and integration tests for Proxmox and Kubernetes.

- [ ] Restore and version-control the complete Hadoop, Spark and Kafka installation roles.
- [ ] Implement and verify real Hadoop HA, Spark execution modes and Kafka quorum configurations.
- [ ] Add functional workload smoke tests and independent readiness checks.
- [ ] Complete JVM agent injection, Grafana dashboard provisioning and Prometheus alert rules.
- [ ] Introduce secure secrets handling, consistent RBAC and an authenticated API boundary.
- [ ] Add CI for Python linting, Angular build/tests and Ansible syntax checks.
- [ ] Add a durable job queue, cancellation and recovery after backend restart.
- [ ] Improve remote-host transport, disk provisioning and reproducible dependency locking.

## Contributing

Contributions should preserve the separation between UI, REST API, orchestration services and infrastructure roles. For each change, document its configuration requirements, avoid committing credentials or generated artifacts, and include relevant validation or test evidence.

## License

No license file was included in the supplied source archive. A license must be selected by the project owners before the repository can be described as open source or distributed under a specific license.

---

<div align="center">

**ClusterOps** — Intelligent infrastructure orchestration for distributed data and cloud-native platforms.

*Agentic AI · MCP · Infrastructure as Code · Proxmox · Kubernetes · Big Data Engineering · DevOps · Observability*

</div>
