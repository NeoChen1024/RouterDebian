//! Shell-style patterns for the exclude settings: "*" matches any text, "?" matches one character. There is no
//! other special character, so a name with "[" matches itself.

pub fn matches(pattern: &str, text: &str) -> bool {
    let (p, t): (Vec<char>, Vec<char>) = (pattern.chars().collect(), text.chars().collect());
    // Positions to go back to after a "*": the classic linear-time wildcard match.
    let (mut pi, mut ti, mut star, mut mark) = (0, 0, None, 0);
    while ti < t.len() {
        if pi < p.len() && (p[pi] == '?' || p[pi] == t[ti]) {
            pi += 1;
            ti += 1;
        } else if pi < p.len() && p[pi] == '*' {
            star = Some(pi);
            mark = ti;
            pi += 1;
        } else if let Some(s) = star {
            pi = s + 1;
            mark += 1;
            ti = mark;
        } else {
            return false;
        }
    }
    p[pi..].iter().all(|&c| c == '*')
}

pub fn any(patterns: &[String], text: &str) -> bool {
    patterns.iter().any(|p| matches(p, text))
}

#[cfg(test)]
mod tests {
    use super::matches;

    #[test]
    fn wildcards() {
        for (p, t, want) in [
            ("veth*", "veth1a2b", true),
            ("veth*", "vethe", true),
            ("veth*", "eth0", false),
            ("*", "", true),
            ("wg-?", "wg-a", true),
            ("wg-?", "wg-ab", false),
            ("*-phone", "wg-canoe-phone", true),
            ("a*b*c", "axxbyyc", true),
            ("a*b*c", "axxbyy", false),
            ("zd[0]", "zd[0]", true),
            ("lo", "lo", true),
            ("lo", "lo0", false),
        ] {
            assert_eq!(matches(p, t), want, "{p} {t}");
        }
    }
}
