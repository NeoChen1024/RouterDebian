//! The JSON document that the page receives. It has a fixed envelope and a map of sections. The program does not
//! need to know the content of a section that the collector sends: it copies the section data unchanged.

use crate::collector::Status;
use serde::Serialize;
use serde_json::value::RawValue;
use std::collections::BTreeMap;

/// Version of the envelope. A new section or a new field in a section does not change it.
pub const VERSION: u32 = 1;

#[derive(Serialize, Clone, Debug)]
pub struct Section {
    /// "dashboard" or "collector".
    pub source: &'static str,
    /// Version of the data of this section. It changes only when a field is removed or changes its meaning.
    pub schema: u32,
    pub time_ms: u64,
    /// Time since the previous sample of this section, or null if the section has no rates in this sample.
    pub interval_ms: Option<f64>,
    pub data: Box<RawValue>,
}

impl Section {
    pub fn new<T: Serialize>(source: &'static str, schema: u32, time_ms: u64, interval_ms: Option<f64>, data: &T) -> Self {
        let data = serde_json::value::to_raw_value(data).expect("a section always serializes");
        Section {
            source,
            schema,
            time_ms,
            interval_ms,
            data,
        }
    }
}

#[derive(Serialize)]
pub struct Snapshot<'a> {
    pub v: u32,
    pub host: Option<&'a str>,
    pub time_ms: u64,
    /// State of the connection to the collector, or null if no collector is configured.
    pub collector: Option<&'a Status>,
    pub sections: BTreeMap<&'a str, &'a Section>,
}

pub fn render(host: Option<&str>, time_ms: u64, collector: Option<&Status>, sections: &[(&str, &Section)]) -> String {
    let snapshot = Snapshot {
        v: VERSION,
        host,
        time_ms,
        collector,
        sections: sections.iter().copied().collect(),
    };
    serde_json::to_string(&snapshot).expect("a snapshot always serializes")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn section_data_is_copied_unchanged() {
        let raw = RawValue::from_string(r#"{"peers":[{"a":1}],"future":true}"#.into()).unwrap();
        let s = Section {
            source: "collector",
            schema: 1,
            time_ms: 5,
            interval_ms: None,
            data: raw,
        };
        let json = render(Some("r1"), 7, None, &[("wireguard", &s)]);
        let v: serde_json::Value = serde_json::from_str(&json).unwrap();
        assert_eq!(v["v"], 1);
        assert_eq!(v["sections"]["wireguard"]["data"]["future"], true);
        assert_eq!(v["sections"]["wireguard"]["source"], "collector");
    }
}
