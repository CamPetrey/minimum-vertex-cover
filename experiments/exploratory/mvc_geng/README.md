# Minimum Vertex Cover on all 6-, 7-, and 8-vertex graph structures

Nauty 2.9.3 generated 13,546 graphs, one labeling per isomorphism class. Each graph has a graph6 string that encodes its edges. The analysis decodes those edges to get degree sequence, leaves, connected components, bipartiteness, and triangles. A graph can have several of these properties. Each is something we can count and compare across graphs.

We solved each graph once for OPT and ran both heuristics with seeds 11, 29, and 47. H1 completed 32 constructions per trial. H2 first used degree and GNN scores, then retried fresh single swaps of unequal GNN scores in rank order, up to 32 constructions in total. H2 can stop when a matching certifies the cover or the swap list is exhausted. Its choices in this experiment are deterministic, so its three trials per graph have the same objective values. The solver source for these results is at commit `c732ea7`.

## First pass and final result

| Vertices | Graphs | Trials per heuristic | H1 first misses | H1 final misses | H2 degree first misses | H2 final misses |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 6 | 156 | 468 | 143 (30.56%) | 0 | 6 (1.28%) | 0 |
| 7 | 1,044 | 3,132 | 1,132 (36.14%) | 0 | 126 (4.02%) | 0 |
| 8 | 12,346 | 37,038 | 13,875 (37.46%) | 6 (0.016%) | 2,190 (5.91%) | 12 (0.032%) |

Each final miss used one extra vertex. On eight vertices, H1 missed on six graphs, each with one seed. H2 missed on four graphs with all three seeds. H2's first GNN construction missed in 1,164 of the 37,035 trials where it ran on eight vertices. The three edgeless-graph trials use the empty cover and skip GNN scoring.

[First-pass versus final-miss chart](../../../presentation/figures/first-vs-final-miss-rate.png)

## Best, average, and worst within each trial

On eight-vertex graphs, 19,767 of H2's 37,038 trials produced at least one oversized candidate. The worst individual candidate was three vertices above OPT. Averaged across trials, the within-trial mean gap was 0.095 extra vertices.

The figure focuses on the 879 eight-vertex trials where both starting covers missed OPT. The box plots the mean gap over the completed candidates in each trial, with a median of 0.800 extra vertices and a middle half from 0.720 to 0.833. The dot shows the mean gap of each trial's best cover, 0.014 extra vertices. The 51 trial means outside the whiskers are recorded in `trap-study.json`.

[H2 candidate gaps and whiskers](../../../presentation/figures/h2-candidate-gaps.png)

## Which score changes are worth a retry?

### Score-swap-only comparison

We compared three swap orders on all 29,930 distinct graphs from the earlier six- through nine-vertex cohorts and on 1,200 sampled graphs of 16, 32, 64, and 128 vertices. The larger suite has 150 planted dense bipartite graphs and 150 connected-clique graphs per size. Their optima follow from the respective matching and disjoint-clique certificates. The selected populations and their per-family results are available with the result tables.

Rank order means sorting vertices by ascending `(GNN score, vertex ID)` and trying unordered pairs by position `(1, 2)`, `(1, 3)`, and so on. The highest-partner policy instead considers the first GNN removals first and tries high-scoring partners before lower-scoring ones. The randomized policy shuffles the eligible unordered pairs. Each starts a fresh candidate from the original scores. All three skip equal-score pairs and end when the candidate budget or the pair list is exhausted. The research harness may stop scoring once exact OPT has been observed because the best gap cannot improve further. The production implementation can use an available certified lower bound for early stopping.

| Cohort and swap budget | Rank order misses | Highest-partner-first misses | Random misses |
| --- | ---: | ---: | ---: |
| 6–9 vertices, 8 swaps | 36 | 30 | 576 |
| 6–9 vertices, 30 swaps | 24 | 24 | 34 |
| 16–128 vertices, 8 swaps | 504 | 6 | 717 |
| 16–128 vertices, 30 swaps | 15 | 3 | 448 |
| 16–128 vertices, 60 swaps | 0 | 0 | 346 |

Trying the highest-scoring partners first reached more optima at the eight-swap budget on the larger samples. Both systematic orders reached the same total by 60 swaps. Nearly all of the larger trials with initially suboptimal covers came from the planted bipartite family. The larger graph results describe these sampled families, with 128 as the largest graph size and 120 as the largest swap budget.

[Swap-order line plot](../../../presentation/figures/gnn-retry-policies.png) · [Pure swap results by size and family](pure-swap-results.csv)

### Comparison with score noise

We compared six initial policies on all 13,546 graphs with six to eight vertices and a uniform sample of 8,192 of the 274,668 nine-vertex structures. The sample was drawn without replacement from the `geng` output indices with seed 412. After seeing where the ordered-swap curve flattened, we added a seventh policy that switches to noise after eight swaps. We then evaluated the same policies on a disjoint validation sample of 8,192 nine-vertex graphs drawn with seed 413. All policies start from the same degree and GNN covers and keep the smallest cover seen. Each alternative runs in the research harness with the same three seeds and up to 30 extra constructions. The exact solution identified the 656 main graphs where both shared starting covers missed. On all other graphs the starting cover is already optimal, so extra candidates cannot affect the comparison. The policies choose their retries based on the learned scores and the first GNN removal order.

| Policy | Still above OPT after 1 retry | After 4 | After 8 | After 30 |
| --- | ---: | ---: | ---: | ---: |
| Eight ordered swaps, then noise | 1,692 | 381 | 18 | 5 |
| Ordered score swaps | 1,692 | 381 | 18 | 11 |
| Random score swaps | 1,622 | 782 | 460 | 16 |
| Ordered anchors, random partners | 1,271 | 600 | 20 | 11 |
| Move removed vertices last, then noise | 1,614 | 385 | 265 | 112 |
| Move first removal last, then noise | 1,614 | 948 | 614 | 205 |
| Score noise | 1,897 | 1,131 | 749 | 210 |

The denominator is 1,968 graph-and-seed trials. Ordered swaps start with the first vertex the GNN removed, trying the highest-scoring partner first. The subsequent removals serve as anchors in their original order, followed by the remaining vertices in score order. Each unequal-score pair is tried once from the original scores. These research policies fall back to the same noise schedule as the noise-only baseline when they exhaust their swaps or postponements.

Ordered anchors with random partners recovered the most optima with one retry in both cohorts. Eight ordered-policy retries left 18 misses on the main cohort compared with 210 after thirty noise retries. Using noise for the remainder brought the count down to five. On the held-out sample, 927 graph-and-seed trials started above OPT. After thirty retries, the hybrid left six misses, ordered swaps and ordered anchors with random partners each left nine, and the noise baseline left 125. These measurements cover small graphs and one labeling per structure.

A separate unrestricted scan tried every unequal-score pair on the 656 hard graphs. It found OPT on 651. There were 339 graphs with more than 30 available pairs. The full scan measures what a single score swap can achieve in this sample.

[Counts and retry CPU timings](retry-policy-results.csv)

## Which graphs were hard, and why?

**H1 frequently missed on its first pass on bipartite graphs.** To compare at similar density, we compared bipartite and nonbipartite graphs separately at each vertex and edge count. We used edge counts with at least five graphs in each group and weighted each edge count by the smaller group. H1's first-pass miss rates were 40.7% versus 23.1% at six vertices, 50.3% versus 26.9% at seven, and 52.7% versus 32.5% at eight. Across all eight-vertex graphs, 10,504 of H1's 13,875 first-pass misses contained a selected vertex that could be dropped while keeping a valid cover. In `G?qbfO` at seed 29, the first pass picked vertex 1. The only size-four cover is `{4, 5, 6, 7}`, so keeping vertex 1 ruled out OPT immediately. After 32 constructions the best cover still contained one extra vertex.

**The first GNN cover also missed more often on bipartite graphs at the same edge count.** For eight-vertex graphs with 12 edges, the GNN cover missed on 3 of 16 bipartite graphs (18.8%) and 36 of 1,296 nonbipartite graphs (2.8%). The chart includes both group sizes at every edge count. Across sizes and edge counts, `follow-up.json` keeps the paired degree/GNN counts. On eight vertices, the first GNN pass reached OPT in 1,311 of the 2,190 trials where the degree pass missed. It also missed in 285 trials where the degree pass had already reached OPT. H2 retains the better cover.

[First-construction miss rate by density and graph type](../../../presentation/figures/miss-rate-by-density-and-type.png)

**Runtime also depends on how many constructions each solver makes.** On eight-vertex graphs with 12 edges, H1 ran 32 constructions and took 329 µs on bipartite graphs and 338 µs on nonbipartite graphs at the median. H2 took 43 µs and 117 µs, respectively, with median construction counts of two and 27. H2 certified its cover after two constructions on 13 of 16 bipartite graphs and 525 of 1,296 nonbipartite graphs at that edge count. The figure groups recorded wall times by graph type and edge count, taking each graph's median across its three timings before taking the group median. Timing includes the profiling and choice recording enabled for these runs.

[Heuristic runtime by density and graph type](../../../presentation/figures/geng-runtime-by-density-and-type.png) · [Timing summary](runtime-by-density-and-type.json)

**The four graphs H2 still misses each have a unique optimum of five.** They have 15 to 17 edges, and H2 returns six vertices after exhausting the eligible score swaps. The trace for each appears in `final-miss-cases.json`.

In `G?refO`, the only size-four cover is `{4, 5, 6, 7}`. The degree pass removed vertices `[3, 2, 4]`. The GNN pass removed `[4, 3, 2]`. Vertex 4 had the lowest learned score, −1.462, so the GNN considered it first. Once vertex 4 left the cover, its neighbors 0, 1, and 7 had to stay. Both passes returned `{0, 1, 5, 6, 7}`. Moving vertex 4 to the end of the removal order recovered `{4, 5, 6, 7}`. The current H2 reached that same optimum on its sixth construction, including the two starting covers.

[Optimal and GNN covers on the same graph](../../../presentation/figures/gnn-failure-covers.png)

### Missing edges in balanced bipartite graphs

We took all 48 connected eight-vertex graphs with a 4–4 bipartition and at least 10 edges. For each graph, we enumerated all independent sets and replayed the first GNN removal order. Every one of the 15 misses became irreversible at the first step where the removed vertices spanned both sides. On 24 other graphs, crossing between sides still led to an optimum.

Every vertex removed from the cover must be nonadjacent to all earlier removals. Once removals span both sides, every cross-edge between the removed vertices has to be missing. A size-four cover on eight vertices requires four removals. In the following patterns, the first GNN pass gives these outcomes:

| Missing-edge pattern | First GNN cover | Range across score-tie orders |
| --- | ---: | ---: |
| No missing edges | 4 | 4 |
| One missing edge | 6 | 6 |
| Two missing edges touching at one vertex | 5 | 5 |
| Two disjoint missing edges | 4 | 4–6 |
| Three missing edges sharing one vertex | 4 | 4 |
| Three missing edges forming a path | 5 | 5 |
| Two touching missing edges, one separate | 5 | 5 |
| Three disjoint missing edges | 4 | 4–6 |

The three-edge star leaves a vertex that can be removed together with three vertices on the other side. The three-edge path shares the same edge count and allows at most three removals from a mixed set. Both heuristics reached OPT after retries on all 48 graphs. On the two-disjoint-missing-edge graph `G?zVf_`, a concrete relabeling changed the first GNN cover from four to six vertices while OPT stayed four. H2 finished with a cover of four vertices under both labelings. The relabeling and both removal orders are recorded in `trap-study.json`. The main study uses one labeling per graph structure.

[Missing-edge bar chart](../../../presentation/figures/gnn-missing-edge-patterns.png) · [Trace and tie-order bounds for all 48 graphs](missing-edge-patterns.csv)

## Files and reproduction

- [Summary with counts and matched comparisons](summary.json)
- [Structure breakdown by exact vertex and edge count](structure-by-edge-count.csv). Use `feature=all` for edge-count totals. Other rows split each edge-count group by the given feature.
- [Figure data and full GNN ranking trace](follow-up.json), including per-stage counts and the effect of considering vertex 4 last.
- [Every graph with a final miss](final-miss-cases.json), including graph6, edge list, all optimal covers, structure, and traces. An incompatible choice marks the first step where the choices made so far cannot agree with any optimal cover.
- [Retry measurements and full single-swap scan summary](retry-policy-results.json). The local `retry-policies.jsonl.gz` records the cohorts and the retry cover sizes on graphs missed by both initial covers.
- [Score-swap-only tables](pure-swap-results.json). The local `pure-swap-trials.jsonl.gz` retains the completed candidate sizes. [Additional larger-graph results with a noise baseline](larger-retry-results.csv).
- The local `n{6,7,8}.jsonl` files record the edges, exact cover, and all six trials with each candidate size. `attempt-gaps.csv` summarizes the candidate gaps per trial. `graph-features.csv` records each graph's structure and miss counts.

From the repository root, generate any missing suites and run the experiments and analysis. Trial data goes to `experiments/local/mvc_geng/score-swaps/`. Swift Charts renders the plots into `presentation/figures/` on macOS. On macOS, `brew install nauty` provides `geng`.

```sh
for n in 6 7 8; do
    manifest="benchmarks/minimum_vertex_cover/external/geng/mvc_geng_n${n}/manifest.json"
    if [ ! -f "$manifest" ]; then
        python tools/generate_geng_suite.py --problem mvc --n "$n" --all \
            --name "mvc_geng_n${n}" --algorithm exhaustive \
            --algorithm heuristic1 --algorithm heuristic2 --no-bound
    fi
done

study=experiments/exploratory/mvc_geng
results=experiments/local/mvc_geng/score-swaps
python3 "$study/run.py" --attempts 32 --jobs 4
python3 "$study/analyze.py"
python3 "$study/follow_up.py"
python3 "$study/trap_study.py"
python3 "$study/retry_study.py" --jobs 4
python3 "$study/pure_swap_study.py" --jobs 4
python3 "$study/larger_retry_study.py" --jobs 4
swift "$study/plot.swift" "$results" presentation/figures
swift "$study/follow_up.swift" "$results" presentation/figures
swift "$study/retry_figures.swift" "$results" presentation/figures
```

Render the timing figure from the saved `n8.jsonl` with Matplotlib installed.

```sh
python3 experiments/exploratory/mvc_geng/runtime_by_density.py
```
