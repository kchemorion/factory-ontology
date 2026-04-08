"""
SAEKI Factory Telemetry Ingestion Pipeline

Demonstrates how streaming MQTT telemetry gets converted to RDF
and validated against SHACL shapes before insertion.

This is a simplified example - production would use:
- Apache Kafka for buffering
- RDF stream processing (RSP-QL)
- Connection pooling to GraphDB
"""

import json
from datetime import datetime, timezone
from dataclasses import dataclass
from typing import Optional
from rdflib import Graph, Namespace, Literal, URIRef, RDF
from rdflib.namespace import XSD, RDFS
# from pyshacl import validate  # Uncomment in production


# =============================================================================
# NAMESPACE DEFINITIONS
# =============================================================================

FACTORY = Namespace("https://saeki.ai/ontology/factory#")
DATA = Namespace("https://saeki.ai/data/factory-one/")
SOSA = Namespace("http://www.w3.org/ns/sosa/")


@dataclass
class TelemetryMessage:
    """Incoming MQTT message structure."""
    topic: str
    value: float
    timestamp: datetime
    quality: Optional[str] = "good"
    
    @classmethod
    def from_mqtt(cls, topic: str, payload: bytes) -> "TelemetryMessage":
        """Parse MQTT payload (assumes JSON)."""
        data = json.loads(payload)
        return cls(
            topic=topic,
            value=float(data["value"]),
            timestamp=datetime.fromisoformat(data.get("timestamp", datetime.now(timezone.utc).isoformat())),
            quality=data.get("quality", "good")
        )


class TelemetryToRDF:
    """
    Converts streaming telemetry to RDF triples.
    
    Design notes:
    - Each reading becomes a named individual
    - URIs are deterministic (topic + timestamp hash) for idempotency
    - Bad quality readings are still ingested but flagged
    """
    
    def __init__(self, sensor_registry: dict[str, URIRef]):
        """
        Args:
            sensor_registry: Maps MQTT topics to sensor URIs
        """
        self.sensor_registry = sensor_registry
        self.reading_counter = 0
    
    def convert(self, message: TelemetryMessage) -> Optional[Graph]:
        """Convert a telemetry message to RDF graph."""
        
        # Look up sensor by topic
        sensor_uri = self.sensor_registry.get(message.topic)
        if sensor_uri is None:
            # Unknown sensor - log and skip
            print(f"WARN: Unknown sensor topic: {message.topic}")
            return None
        
        # Create deterministic reading URI
        reading_id = f"reading-{hash((message.topic, message.timestamp.isoformat())) % 10**12:012d}"
        reading_uri = DATA[reading_id]
        
        # Build RDF graph
        g = Graph()
        g.bind("factory", FACTORY)
        g.bind("data", DATA)
        g.bind("sosa", SOSA)
        
        # Reading triples
        g.add((reading_uri, RDF.type, FACTORY.TelemetryReading))
        g.add((reading_uri, FACTORY.readingValue, Literal(message.value, datatype=XSD.double)))
        g.add((reading_uri, FACTORY.timestamp, Literal(message.timestamp.isoformat(), datatype=XSD.dateTime)))
        
        # Link to sensor
        g.add((sensor_uri, FACTORY.generatedReading, reading_uri))
        
        # Quality flag (for downstream filtering)
        if message.quality != "good":
            g.add((reading_uri, FACTORY.dataQuality, Literal(message.quality)))
        
        return g
    
    def batch_convert(self, messages: list[TelemetryMessage]) -> Graph:
        """Convert a batch of messages to a single graph (for bulk insert)."""
        combined = Graph()
        combined.bind("factory", FACTORY)
        combined.bind("data", DATA)
        
        for msg in messages:
            g = self.convert(msg)
            if g:
                combined += g
        
        return combined


class AnomalyDetector:
    """
    Simple threshold-based anomaly detection.
    
    In production, this would be ML-based, but the RDF output
    pattern stays the same.
    """
    
    def __init__(self, thresholds: dict[str, tuple[float, float]]):
        """
        Args:
            thresholds: Maps MQTT topics to (min, max) acceptable ranges
        """
        self.thresholds = thresholds
        self.anomaly_counter = 0
    
    def check(self, message: TelemetryMessage) -> Optional[Graph]:
        """Check if reading is anomalous, return RDF if so."""
        
        bounds = self.thresholds.get(message.topic)
        if bounds is None:
            return None
        
        min_val, max_val = bounds
        if min_val <= message.value <= max_val:
            return None  # Normal reading
        
        # Anomaly detected - create RDF
        self.anomaly_counter += 1
        anomaly_id = f"anomaly-{self.anomaly_counter:06d}"
        anomaly_uri = DATA[anomaly_id]
        
        alert_id = f"alert-{self.anomaly_counter:06d}"
        alert_uri = DATA[alert_id]
        
        g = Graph()
        g.bind("factory", FACTORY)
        g.bind("data", DATA)
        
        # Determine anomaly type based on sensor
        if "temp" in message.topic:
            anomaly_type = FACTORY.ThermalAnomaly
        elif "vib" in message.topic:
            anomaly_type = FACTORY.VibrationAnomaly
        else:
            anomaly_type = FACTORY.Anomaly
        
        # Anomaly triples
        g.add((anomaly_uri, RDF.type, anomaly_type))
        g.add((anomaly_uri, FACTORY.timestamp, Literal(message.timestamp.isoformat(), datatype=XSD.dateTime)))
        g.add((anomaly_uri, RDFS.comment, Literal(
            f"Value {message.value} outside bounds [{min_val}, {max_val}]"
        )))
        
        # Alert triples
        g.add((alert_uri, RDF.type, FACTORY.Alert))
        g.add((alert_uri, FACTORY.triggeredBy, anomaly_uri))
        g.add((alert_uri, FACTORY.timestamp, Literal(message.timestamp.isoformat(), datatype=XSD.dateTime)))
        
        # Severity based on how far out of bounds
        if message.value > max_val * 1.2 or message.value < min_val * 0.8:
            g.add((alert_uri, FACTORY.hasSeverity, FACTORY.SeverityCritical))
        else:
            g.add((alert_uri, FACTORY.hasSeverity, FACTORY.SeverityWarning))
        
        return g


# =============================================================================
# EXAMPLE USAGE
# =============================================================================

def main():
    """Demonstrate the ingestion pipeline."""
    
    # Sensor registry (would be loaded from GraphDB in production)
    sensor_registry = {
        "factory/cnc/dmg001/spindle/temperature": DATA["sensor-cnc001-spindle-temp"],
        "factory/cnc/dmg001/spindle/vibration": DATA["sensor-cnc001-spindle-vib"],
        "factory/cnc/dmg001/power": DATA["sensor-cnc001-power"],
    }
    
    # Anomaly thresholds
    thresholds = {
        "factory/cnc/dmg001/spindle/temperature": (10.0, 50.0),  # °C
        "factory/cnc/dmg001/spindle/vibration": (0.0, 1.0),  # mm/s
    }
    
    # Initialize pipeline components
    converter = TelemetryToRDF(sensor_registry)
    detector = AnomalyDetector(thresholds)
    
    # Simulate incoming messages
    messages = [
        TelemetryMessage(
            topic="factory/cnc/dmg001/spindle/temperature",
            value=42.3,
            timestamp=datetime(2026, 4, 8, 9, 0, 0, tzinfo=timezone.utc)
        ),
        TelemetryMessage(
            topic="factory/cnc/dmg001/spindle/temperature",
            value=58.7,  # Anomaly!
            timestamp=datetime(2026, 4, 8, 9, 0, 5, tzinfo=timezone.utc)
        ),
        TelemetryMessage(
            topic="factory/cnc/dmg001/spindle/vibration",
            value=0.85,
            timestamp=datetime(2026, 4, 8, 9, 0, 0, tzinfo=timezone.utc)
        ),
    ]
    
    # Process messages
    output_graph = Graph()
    output_graph.bind("factory", FACTORY)
    output_graph.bind("data", DATA)
    
    for msg in messages:
        # Convert to RDF
        reading_graph = converter.convert(msg)
        if reading_graph:
            output_graph += reading_graph
        
        # Check for anomalies
        anomaly_graph = detector.check(msg)
        if anomaly_graph:
            output_graph += anomaly_graph
            print(f"⚠️  ANOMALY: {msg.topic} = {msg.value}")
    
    # Output as Turtle
    print("\n" + "="*60)
    print("GENERATED RDF:")
    print("="*60)
    print(output_graph.serialize(format="turtle"))
    
    # In production, you would:
    # 1. Validate against SHACL shapes
    # 2. Insert into GraphDB via SPARQL UPDATE
    # 3. Publish anomaly alerts to notification system


if __name__ == "__main__":
    main()
