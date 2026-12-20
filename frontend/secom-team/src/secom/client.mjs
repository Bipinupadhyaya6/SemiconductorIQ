export async function readReview(signal) {
  async function read(path) {
    const response = await fetch("/api/v1/" + path, {signal, cache: "no-store"});
    const json = await response.json().catch(() => null);
    if (!response.ok || !json) {
      const detail = typeof json?.detail === "string" ? json.detail : "Check the API on port 8013.";
      throw Error(path + " (" + response.status + ") · " + detail);
    }
    return json;
  }
  const [server, model, result, history] = await Promise.all(
    ["team/status","model/status","team/validation","monitoring/validation"].map(read)
  );
  const {queues, metrics} = result;
  if (!model.ready || model.sensor_count !== 590 || model.sensor_order_sha256 !== server.sensor_order_sha256 ||
      model.model_version !== queues.model_version || !queues.review_only ||
      model.model_version !== history.model_version || result.scope !== "historical_validation" ||
      queues.records !== history.drift.rows || queues.unique_reviews !== metrics.unique_reviews) {
    throw Error("The API and saved validation results differ. Recheck the export and handoff.");
  }
  return {server, model, queues, metrics, source:result.source, drift:history.drift};
}
