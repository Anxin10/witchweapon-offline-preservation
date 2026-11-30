package com.codex.witchweapon.transport;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** Case-insensitive HTTP header collection, including repeated request fields. */
public final class Headers {
    private final Map<String, List<String>> values = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);

    public void add(String name, String value) {
        List<String> entries = values.get(name);
        if (entries == null) {
            entries = new ArrayList<>();
            values.put(name, entries);
        }
        entries.add(value);
    }

    public void set(String name, String value) {
        ArrayList<String> entries = new ArrayList<>();
        entries.add(value);
        values.put(name, entries);
    }

    public List<String> get(String name) {
        List<String> entries = values.get(name);
        return entries == null ? null : Collections.unmodifiableList(entries);
    }

    public String getFirst(String name) {
        List<String> entries = values.get(name);
        return entries == null || entries.isEmpty() ? null : entries.get(0);
    }

    public Map<String, List<String>> entries() {
        return Collections.unmodifiableMap(values);
    }
}
