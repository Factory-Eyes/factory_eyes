#!/bin/bash
# Creates the Factory Eyes Kafka topics. Safe to run many times.
set -euo pipefail

BOOTSTRAP="${BOOTSTRAP:-kafka:9092}"
KT=/opt/kafka/bin/kafka-topics.sh
DAY_MS=86400000

create_topic() {
  local name=$1 partitions=$2 days=$3
  echo "Creating topic: $name (partitions=$partitions, retention=${days}d)"
  $KT --bootstrap-server "$BOOTSTRAP" --create --if-not-exists \
      --topic "$name" --partitions "$partitions" --replication-factor 1 \
      --config retention.ms=$((days * DAY_MS))
}

#            name              partitions  retention (days)
create_topic telemetry          3          14
create_topic vision             3          14
create_topic shift-events       3          14
create_topic aligned-context    3          14
create_topic recommendations    3          14
create_topic dead-letter        1          30

echo "Topics now in Kafka:"
$KT --bootstrap-server "$BOOTSTRAP" --list
