//! # CW1: a static network — components and processes, nothing running
//!
//! This is the first step of `research/closure-world/DESIGN.md` (`§10`, `CW1`) and
//! it answers exactly one question: **is there a set of components that every
//! one of its members is produced or restored by, using only that set?**
//!
//! The criterion is `DESIGN.md` `§5.1`, read strictly: "each critical component
//! is produced or restored by at least one internal process". "Internal" is doing
//! the work in that sentence, so the test needs a definition, and the honest one
//! is a **self-sustaining set**: a set `S` of components such that every member
//! of `S` is produced by some process whose external input is empty and whose
//! consumed components all lie in `S`.
//!
//! ## Why a per-component check is not enough (the planted defect)
//!
//! A chain `external -> Y -> Z` has a producer for every component: `Y` is made
//! by the uptake process, `Z` by a process consuming `Y`. A naive "every critical
//! component has a producer" test therefore passes, and the chain is declared
//! closed although nothing in it closes. The fixed point below rejects it: the
//! uptake process draws on the environment, so it cannot seed the set, and `Y`
//! has no other producer.
//!
//! ## What this module is NOT
//!
//! * It is **not** a living system and does not claim to be one. No flows, no
//!   energy, no damage, no death, no dynamics — those are `CW2` and `CW3`. The
//!   word "alive" has no place in this file.
//! * It is **not** a certificate that closure can be *maintained*: a graph can be
//!   structurally closed and still carry zero flux. `DESIGN.md` says this
//!   explicitly, and the audit of 02.12 repeated it. Structural closure is a
//!   descriptor, not a proof of life.
//! * The strongly connected component sizes are reported as a **shape
//!   descriptor** only. `DESIGN.md` `§5.1` warns that two independent loops have
//!   a large SCC fraction while the whole is not one organisation, so the verdict
//!   is never derived from the fraction.

#![forbid(unsafe_code)]

/// One component of the organisation.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Component {
    /// Stable name, used in reports.
    pub id: String,
    /// Is the organisation impossible without it? Only critical components are
    /// required to lie in the self-sustaining set.
    pub critical: bool,
}

impl Component {
    /// A critical component.
    pub fn critical(id: impl Into<String>) -> Self {
        Self { id: id.into(), critical: true }
    }

    /// A component the organisation can do without.
    pub fn optional(id: impl Into<String>) -> Self {
        Self { id: id.into(), critical: false }
    }
}

/// One process: consumes components, produces (or restores) components.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Process {
    /// Stable name, used in reports.
    pub id: String,
    /// Indices into the component list this process consumes.
    pub consumes: Vec<usize>,
    /// Indices into the component list this process produces or restores.
    pub produces: Vec<usize>,
    /// What must come from outside for this process to run at all. A process
    /// with a non-empty list cannot seed a self-sustaining set.
    pub external_input: Vec<String>,
}

impl Process {
    /// A process with no external input.
    pub fn internal(id: impl Into<String>, consumes: Vec<usize>, produces: Vec<usize>) -> Self {
        Self { id: id.into(), consumes, produces, external_input: Vec::new() }
    }

    /// A process that also needs something from outside.
    pub fn with_external(
        id: impl Into<String>,
        consumes: Vec<usize>,
        produces: Vec<usize>,
        external_input: Vec<String>,
    ) -> Self {
        Self { id: id.into(), consumes, produces, external_input }
    }
}

/// Why a network is not a closed candidate.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Break {
    /// A critical component is not in the self-sustaining set.
    Unproduced { component: String },
    /// A process cannot run because a component it consumes is not sustained.
    MissingInput { process: String, component: String },
    /// A process exists only to relay an external input and produces nothing.
    ExternalOnly { process: String, needs: Vec<String> },
}

/// Structural verdict. Deliberately a descriptor, not a claim about life.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Verdict {
    /// Every critical component lies in the self-sustaining set, no break found.
    ClosedCandidate,
    /// At least one break.
    NotClosed,
}

/// A static component/process network.
#[derive(Debug, Clone, PartialEq)]
pub struct ClosureNetwork {
    /// Components, in index order.
    pub components: Vec<Component>,
    /// Processes, in index order.
    pub processes: Vec<Process>,
}

impl ClosureNetwork {
    /// Build a network.
    pub fn new(components: Vec<Component>, processes: Vec<Process>) -> Self {
        Self { components, processes }
    }

    /// The maximal self-sustaining set, as a per-component mask.
    ///
    /// Computed as a decreasing fixed point: start from "everything is
    /// sustained", and repeatedly drop a component when no process with an empty
    /// external input produces it from components that are still sustained.
    /// A process consuming an out-of-range index cannot run and sustains nothing.
    pub fn self_sustaining(&self) -> Vec<bool> {
        let n = self.components.len();
        let mut keep = vec![true; n];
        loop {
            let mut next = keep.clone();
            for i in 0..n {
                if !keep[i] {
                    continue;
                }
                let produced = self.processes.iter().any(|p| {
                    p.external_input.is_empty()
                        && p.produces.contains(&i)
                        && p.consumes.iter().all(|&c| c < n && keep[c])
                });
                if !produced {
                    next[i] = false;
                }
            }
            if next == keep {
                return keep;
            }
            keep = next;
        }
    }

    /// Does at least one process produce or restore this component, ignoring
    /// whether the process itself can run? Diagnostic only — closure is decided
    /// by [`ClosureNetwork::self_sustaining`].
    pub fn has_any_producer(&self) -> Vec<bool> {
        let mut out = vec![false; self.components.len()];
        for p in &self.processes {
            for &c in &p.produces {
                if c < out.len() {
                    out[c] = true;
                }
            }
        }
        out
    }

    /// The breaks, in a deterministic order.
    ///
    /// Order: unsustained critical components (by index), then unrunnable
    /// processes (process index, then component index), then external-only
    /// relays. The last two report what the first cannot name.
    pub fn breaks(&self) -> Vec<Break> {
        let sustained = self.self_sustaining();
        let n = self.components.len();
        let mut out = Vec::new();
        for (i, c) in self.components.iter().enumerate() {
            if c.critical && !sustained[i] {
                out.push(Break::Unproduced { component: c.id.clone() });
            }
        }
        for p in &self.processes {
            if !p.external_input.is_empty() {
                continue;
            }
            for &c in &p.consumes {
                if c < n && !sustained[c] {
                    out.push(Break::MissingInput {
                        process: p.id.clone(),
                        component: self.components[c].id.clone(),
                    });
                }
            }
        }
        for p in &self.processes {
            if !p.external_input.is_empty() && p.produces.is_empty() {
                out.push(Break::ExternalOnly {
                    process: p.id.clone(),
                    needs: p.external_input.clone(),
                });
            }
        }
        out
    }

    /// Structural verdict.
    pub fn verdict(&self) -> Verdict {
        if self.breaks().is_empty() {
            Verdict::ClosedCandidate
        } else {
            Verdict::NotClosed
        }
    }

    /// Node count of the bipartite graph (components + processes).
    pub fn node_count(&self) -> usize {
        self.components.len() + self.processes.len()
    }

    /// Sizes of the strongly connected components of the bipartite graph, largest
    /// first. Size-1 entries are nodes that lie on no cycle.
    ///
    /// Edges: a process points at what it produces; a component points at the
    /// processes that consume it. A cycle therefore means "this component comes
    /// back to itself through internal processes".
    pub fn scc_sizes(&self) -> Vec<usize> {
        let n = self.node_count();
        let base = self.components.len();
        let mut adj: Vec<Vec<usize>> = vec![Vec::new(); n];
        for (pi, p) in self.processes.iter().enumerate() {
            let pnode = base + pi;
            for &c in &p.produces {
                if c < base {
                    adj[pnode].push(c);
                }
            }
            for &c in &p.consumes {
                if c < base {
                    adj[c].push(pnode);
                }
            }
        }
        let mut sizes = Vec::new();
        let mut index = vec![usize::MAX; n];
        let mut low = vec![0usize; n];
        let mut on_stack = vec![false; n];
        let mut stack: Vec<usize> = Vec::new();
        let mut counter = 0usize;
        // Iterative Tarjan: the graphs here are tiny, but recursion depth would
        // be unbounded on a malformed input.
        for start in 0..n {
            if index[start] != usize::MAX {
                continue;
            }
            let mut call: Vec<(usize, usize)> = vec![(start, 0)];
            while let Some((v, mut ei)) = call.pop() {
                if ei == 0 {
                    index[v] = counter;
                    low[v] = counter;
                    counter += 1;
                    stack.push(v);
                    on_stack[v] = true;
                }
                let mut descended = false;
                while ei < adj[v].len() {
                    let w = adj[v][ei];
                    ei += 1;
                    if index[w] == usize::MAX {
                        call.push((v, ei));
                        call.push((w, 0));
                        descended = true;
                        break;
                    } else if on_stack[w] {
                        low[v] = low[v].min(index[w]);
                    }
                }
                if descended {
                    continue;
                }
                if low[v] == index[v] {
                    let mut size = 0usize;
                    while let Some(w) = stack.pop() {
                        on_stack[w] = false;
                        size += 1;
                        if w == v {
                            break;
                        }
                    }
                    sizes.push(size);
                }
                if let Some(&(parent, _)) = call.last() {
                    low[parent] = low[parent].min(low[v]);
                }
            }
        }
        sizes.sort_unstable_by(|a, b| b.cmp(a));
        sizes
    }

    /// Fraction of nodes inside the largest strongly connected component.
    ///
    /// Descriptor only: two independent loops give a large fraction while the
    /// whole is not closed. Closure is decided by
    /// [`ClosureNetwork::verdict`], never by this number.
    pub fn scc_fraction(&self) -> f64 {
        let n = self.node_count();
        if n == 0 {
            return 0.0;
        }
        let largest = self.scc_sizes().first().copied().unwrap_or(0);
        largest as f64 / n as f64
    }
}
