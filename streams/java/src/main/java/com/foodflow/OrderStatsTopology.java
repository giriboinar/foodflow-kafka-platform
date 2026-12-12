package com.foodflow;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.KafkaStreams;
import org.apache.kafka.streams.StreamsBuilder;
import org.apache.kafka.streams.StreamsConfig;
import org.apache.kafka.streams.kstream.Consumed;
import org.apache.kafka.streams.kstream.Grouped;
import org.apache.kafka.streams.kstream.KStream;
import org.apache.kafka.streams.kstream.KTable;
import org.apache.kafka.streams.kstream.Materialized;
import org.apache.kafka.streams.kstream.Produced;

import java.util.Properties;

/**
 * Kafka Streams topology: the Java equivalent of streams/aggregator.py.
 * Reads {@code order-delivered} events (JSON envelope), groups by
 * restaurant id, and maintains a running count + revenue total per
 * restaurant in a state store, published to {@code order-stats}.
 */
public class OrderStatsTopology {
    static final ObjectMapper MAPPER = new ObjectMapper();

    public static StreamsBuilder buildTopology() {
        StreamsBuilder builder = new StreamsBuilder();
        KStream<String, String> delivered = builder.stream(
                "order-delivered", Consumed.with(Serdes.String(), Serdes.String()));
        KTable<String, String> stats = delivered
                .mapValues(OrderStatsTopology::toRestaurantRevenue)
                .filter((key, value) -> value != null)
                .groupBy((key, value) -> value.restaurantId(),
                        Grouped.with(Serdes.String(), Serdes.String()))
                .aggregate(
                        () -> "0,0",
                        (restaurantId, revenue, aggregate) -> addRevenue(aggregate, revenue),
                        Materialized.with(Serdes.String(), Serdes.String()));
        stats.toStream().to("order-stats", Produced.with(Serdes.String(), Serdes.String()));
        return builder;
    }

    /** Parse one envelope; returns "restaurantId,revenue" or null. */
    static Revenue toRestaurantRevenue(String json) {
        try {
            JsonNode payload = MAPPER.readTree(json).path("payload");
            return new Revenue(
                    payload.path("restaurant_id").asText(),
                    payload.path("total").asInt());
        } catch (Exception e) {
            return null;
        }
    }

    static String addRevenue(String aggregate, Revenue revenue) {
        String[] parts = aggregate.split(",");
        long count = Long.parseLong(parts[0]) + 1;
        long total = Long.parseLong(parts[1]) + revenue.amount();
        return count + "," + total;
    }

    record Revenue(String restaurantId, int amount) {
    }

    public static void main(String[] args) {
        Properties props = new Properties();
        props.put(StreamsConfig.APPLICATION_ID_CONFIG, "foodflow-order-stats");
        props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
                System.getenv().getOrDefault("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"));
        props.put(StreamsConfig.DEFAULT_KEY_SERDE_CLASS_CONFIG, Serdes.String().getClass());
        props.put(StreamsConfig.DEFAULT_VALUE_SERDE_CLASS_CONFIG, Serdes.String().getClass());
        KafkaStreams streams = new KafkaStreams(buildTopology().build(), props);
        Runtime.getRuntime().addShutdownHook(new Thread(streams::close));
        streams.start();
    }
}
