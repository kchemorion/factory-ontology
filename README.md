# SAEKI Factory ONE Ontology

A semantic framework for autonomous factory digital twins. This ontology bridges low-level machine telemetry to high-level manufacturing logic, enabling AI agents to reason about physical manufacturing systems.

## 🎯 Purpose

This ontology turns physical factory chaos into structured, actionable intelligence. It defines how software "thinks" about:

- **Machines** — CNC, robots, 3D printers, their states and capabilities
- **Sensors** — What they observe, their data streams, sampling rates
- **Telemetry** — Time-series readings with proper semantics
- **Operations** — Manufacturing actions, tooling, materials
- **Anomalies** — Fault detection, alerts, severity classification

## 📁 Structure

```
saeki-factory-ontology/
├── ontology/
│   └── factory-core.ttl      # TBox: Classes, properties, constraints (OWL)
├── data/
│   └── factory-one-instances.ttl  # ABox: Sample machines, sensors, readings
├── shapes/
│   └── factory-shapes.ttl    # SHACL validation rules
├── queries/
│   └── competency-questions.sparql  # 15 analytical queries
└── README.md
```

## 🔧 Key Design Decisions

### 1. Built for Streaming Data
- Every sensor has an `mqttTopic` property for direct MQTT integration
- `opcuaNodeId` links machines to OPC-UA server namespaces
- Telemetry readings are first-class citizens with timestamps and values

### 2. State Machine Pattern
Machine states (Idle, Running, Error, Maintenance, WarmingUp) are modeled as OWL classes with state transitions as events. This enables:
- Real-time state tracking
- State transition history
- OEE calculations via SPARQL

### 3. SHACL for Messy Data
Factory data is messy. The SHACL shapes are designed to:
- Catch bad data before it breaks downstream systems
- Use severity levels (Violation, Warning, Info) for triage
- Include domain-specific rules (e.g., temperature sanity checks)

### 4. Extensible via SOSA/SSN
Sensor modeling extends W3C's Sensor, Observation, Sample, Actuator (SOSA) ontology for interoperability with IoT standards.

## 🚀 Quick Start

### Load into GraphDB / Stardog / Jena

```bash
# Load ontology
riot --validate ontology/factory-core.ttl

# Load instance data
riot --validate data/factory-one-instances.ttl

# Validate with SHACL
shacl validate --shapes shapes/factory-shapes.ttl --data data/factory-one-instances.ttl
```

### Example Query: Current Machine States

```sparql
PREFIX : <https://saeki.ai/ontology/factory#>

SELECT ?machine ?machineId ?state
WHERE {
    ?machine a :Machine ;
             :machineId ?machineId ;
             :hasCurrentState ?stateInstance .
    ?stateInstance rdfs:label ?state .
}
```

## 📊 Competency Questions

The ontology answers 15 key questions (see `queries/competency-questions.sparql`):

| CQ | Question | Use Case |
|----|----------|----------|
| 01 | Current state of all machines | Real-time dashboard |
| 02 | Machines in error state | Alert dispatch |
| 03 | Sensors for a machine with MQTT topics | Pipeline integration |
| 04 | Temperature time series in window | Trend analysis |
| 05 | Temperature anomalies above threshold | Predictive maintenance |
| 06 | Operations in a job | Job tracking |
| 07 | Tools below 50% life | Inventory management |
| 08 | Active alerts with severity | Incident response |
| 09 | State transitions over time | OEE calculation |
| 10 | Machines that process a material | Job routing |
| 11 | Print job progress | ETA calculation |
| 12 | Correlate vibration + temperature | Root cause analysis |
| 13 | Machines per work cell | Load balancing |
| 14 | Data volume estimation | Pipeline sizing |
| 15 | Digital twin CONSTRUCT | API response |

## 🏭 Modeled Equipment

Based on SAEKI Factory ONE specifications:

- **5-Axis CNC** — DMG MORI DMU 50 with spindle sensors, axis encoders
- **Industrial Robots** — KUKA KR 60-3 with joint encoders, torque sensing
- **SLS Printers** — EOS P 396 with chamber temperature, laser power, oxygen level

## 🔄 Integration Points

| System | Integration |
|--------|-------------|
| OPC-UA | `opcuaNodeId` property on all physical assets |
| MQTT | `mqttTopic` property on all sensors |
| REST API | SPARQL CONSTRUCT queries return JSON-LD |
| Time-series DB | Telemetry readings link to InfluxDB/TimescaleDB |

## 📜 Standards Alignment

- **OWL 2 DL** — Ontology language
- **SHACL** — Validation shapes
- **SOSA/SSN** — Sensor modeling (W3C)
- **QUDT** — Units of measure (referenced)
- **SKOS** — Severity levels, taxonomies

## 🛠️ Next Steps

For production deployment:

1. **Event sourcing** — Model state transitions as immutable event log
2. **Reasoning rules** — Add SWRL/SPIN rules for anomaly inference
3. **Named graphs** — Partition by work cell, time window, or data source
4. **GraphQL layer** — Schema generation from ontology for API
5. **Digital twin sync** — Real-time RDF stream processing (RSP-QL)

## 📝 Author

Francis Chemorion  
Senior Knowledge Engineer  
[LinkedIn](https://linkedin.com/in/francis-chemorion) | [GitHub](https://github.com/kchemorion)

---

*Built as a portfolio demonstration for SAEKI's Senior Ontology Engineer position.*
