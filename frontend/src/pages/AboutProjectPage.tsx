import { Activity, Database, GitBranch, Radio, Server, Wind } from 'lucide-react'

const stages = [
  ['1', 'Collect', 'Provider adapters request air-quality data and retain provider, units, timestamps, and data classification.'],
  ['2', 'Ingest', 'The collector publishes raw records to Kafka; invalid records are routed to a dead-letter topic.'],
  ['3', 'Process', 'PySpark validates streams, performs event-time window aggregation, and publishes processed data and alert candidates.'],
  ['4', 'Persist', 'Spark writes recent application records to SQLite and analytical batch history to Parquet.'],
  ['5', 'Present', 'FastAPI exposes records and operational evidence to the React dashboard through REST and WebSocket endpoints.'],
]

const concepts = [
  ['RDD and DataFrame', 'The batch module demonstrates RDD map/reduceByKey and DataFrame filtering, grouping, and aggregation.'],
  ['Lazy evaluation and DAG', 'Transformations build a plan; actions such as count and collect trigger jobs. Explain plans and live Spark UI telemetry provide execution evidence.'],
  ['Partitions, parallelism, and shuffle', 'The benchmark sweeps partition counts and performs repartition/groupBy operations. More partitions do not guarantee faster laptop runs.'],
  ['Caching and Spark SQL', 'The benchmark compares repeated cached and uncached actions and executes an equivalent grouped query in Spark SQL.'],
  ['Structured Streaming', 'Kafka streams use micro-batches. Event-time windows use watermarks to bound late data, and checkpoints support query recovery.'],
  ['Benchmarking', 'A repeatable benchmark workload runs equivalent count/sum/max operations in sequential Python and Spark. Output equivalence, timing, throughput, speedup, and efficiency are recorded when available.'],
]

export default function AboutProjectPage() {
  return <>
    <section className="page-heading">
      <div>
        <div className="eyebrow">PROJECT GUIDE</div>
        <h1>About AirPulse Pakistan</h1>
        <p className="page-subtitle">A semester project demonstrating an end-to-end data engineering pipeline and practical Apache Spark concepts.</p>
      </div>
      <div className="heading-meta"><span>Parallel &amp; Distributed Computing</span></div>
    </section>

    <section className="about-project-hero">
      <div><span className="section-kicker"><Wind size={13} /> PROJECT PURPOSE</span>
        <h2>Air quality monitoring with an honest, observable data pipeline.</h2>
        <p>AirPulse collects, processes, stores, and visualizes air-quality records for selected cities in Pakistan. It demonstrates how streaming and parallel data-processing concepts fit into an integrated application.</p>
      </div>
      <div className="about-project-stack">
        <span><Radio size={15} /> Kafka + PySpark</span>
        <span><Server size={15} /> FastAPI</span>
        <span><Activity size={15} /> React + TypeScript</span>
        <span><Database size={15} /> SQLite + Parquet</span>
      </div>
    </section>

    <section className="panel about-project-section">
      <div className="panel-heading"><div><h2>End-to-end data flow</h2><p>Each stage has a defined role in the application pipeline.</p></div><GitBranch size={19} /></div>
      <ol className="about-project-flow">
        {stages.map(([number, title, description]) => <li key={number}>
          <span>{number}</span><div><h3>{title}</h3><p>{description}</p></div>
        </li>)}
      </ol>
    </section>

    <section className="about-project-concepts">
      <div className="section-heading"><div><h2>Apache Spark concepts demonstrated</h2><p>Open PDC Performance for actual saved benchmark artifacts and live Spark telemetry.</p></div></div>
      <div className="about-project-concept-grid">
        {concepts.map(([title, description]) => <article className="panel" key={title}>
          <h3>{title}</h3><p>{description}</p>
        </article>)}
      </div>
    </section>

    <footer className="page-footer">AirPulse Pakistan <span>·</span> About Project <span>·</span> PDC semester project</footer>
  </>
}
