import { useState } from "react";
import { LabelResults } from "./LabelResults";
import {
  type ButtonMap,
  type Device,
  type LabelResult,
  type PageButton,
  postJson,
  type Run,
} from "./types";

const DEVICES: Device[] = ["phone", "desktop"];

const DID: Record<PageButton["status"], string> = {
  dead: "Does nothing",
  works: "Responds",
  skipped: "Not clicked",
};

const shown = (name: string) => name || "(no name)";

function isLabelOf(label: LabelResult, map: ButtonMap, button: PageButton) {
  return (
    label.page === map.page &&
    label.device === map.device &&
    label.kind === button.kind &&
    label.name === button.name &&
    label.nth === button.nth
  );
}

/** The page's picture with a box to click over each of its buttons and links. */
function Picture({
  src,
  map,
  picked,
  onPick,
}: Readonly<{
  src: string;
  map: ButtonMap;
  picked: PageButton | null;
  onPick: (button: PageButton) => void;
}>) {
  return (
    <div className="picture-scroll">
      <div className={`picture ${map.device}`}>
        <img
          src={src}
          alt={`${map.page} on a ${map.device} screen`}
          style={{
            aspectRatio: `${String(map.width)} / ${String(map.height)}`,
          }}
        />
        {map.buttons.map((b, i) => (
          <button
            key={i}
            type="button"
            className={`box ${b.status}`}
            aria-label={`${String(i + 1)}: ${shown(b.name)}, ${b.kind}, ${DID[b.status].toLowerCase()}`}
            aria-pressed={b === picked}
            style={{
              left: `${String(b.x)}%`,
              top: `${String(b.y)}%`,
              width: `${String(b.w)}%`,
              height: `${String(b.h)}%`,
            }}
            onClick={() => {
              onPick(b);
            }}
          >
            <span>{i + 1}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

/** What a click on the picked button did, and a box to say what it should do instead. */
function Picked({
  runId,
  map,
  button,
  before,
  onChecked,
}: Readonly<{
  runId: string;
  map: ButtonMap;
  button: PageButton;
  before: string;
  onChecked: (run: Run) => void;
}>) {
  const [expected, setExpected] = useState(before);
  const [state, setState] = useState<"idle" | "checking" | "failed">("idle");

  async function check() {
    setState("checking");
    try {
      const run = await postJson<Run>(`/api/runs/${runId}/labels`, {
        page: map.page,
        device: map.device,
        kind: button.kind,
        name: button.name,
        nth: button.nth,
        expected: expected.trim(),
      });
      setState("idle");
      onChecked(run);
    } catch {
      setState("failed");
    }
  }

  return (
    <div className="finding expected">
      <h3>{shown(button.name)}</h3>
      <p>
        {button.happened ||
          "Not clicked in this run: it's a link to another page, a repeat, or it couldn't be clicked."}
      </p>
      <label>
        What should it do?
        <textarea
          rows={2}
          maxLength={200}
          placeholder="Open the sign-up form"
          value={expected}
          onChange={(e) => {
            setExpected(e.target.value);
          }}
        />
      </label>
      <button
        type="button"
        className="primary"
        disabled={!expected.trim() || state === "checking"}
        onClick={() => void check()}
      >
        {state === "checking" ? "Checking…" : "Check this button"}
      </button>
      {state === "failed" && (
        <p className="failed" role="alert">
          The button couldn't be checked. Is the site still up?
        </p>
      )}
    </div>
  );
}

/** Chooses which page and screen to show. */
function MapControls({
  pages,
  page,
  device,
  onPage,
  onDevice,
}: Readonly<{
  pages: string[];
  page: string;
  device: Device;
  onPage: (page: string) => void;
  onDevice: (device: Device) => void;
}>) {
  return (
    <div className="map-controls">
      {pages.length > 1 && (
        <label>
          Page{" "}
          <select
            value={page}
            onChange={(e) => {
              onPage(e.target.value);
            }}
          >
            {pages.map((p) => (
              <option key={p}>{p}</option>
            ))}
          </select>
        </label>
      )}
      <fieldset className="pills">
        <legend>Screen</legend>
        {DEVICES.map((d) => (
          <label key={d} className="pill">
            <input
              type="radio"
              name="screen"
              checked={device === d}
              onChange={() => {
                onDevice(d);
              }}
            />
            {d === "phone" ? "Phone" : "Desktop"}
          </label>
        ))}
      </fieldset>
    </div>
  );
}

/** Each page's buttons on a picture of it, with the ones that do nothing marked. */
export function Buttons({
  runId,
  maps,
  labels,
  onChecked,
}: Readonly<{
  runId: string;
  maps: ButtonMap[];
  labels: LabelResult[];
  onChecked: (run: Run) => void;
}>) {
  const [page, setPage] = useState(maps.at(0)?.page ?? "");
  const [device, setDevice] = useState<Device>("phone");
  const [picked, setPicked] = useState<number | null>(null);

  if (maps.length === 0) return null;
  const map = maps.find((m) => m.page === page && m.device === device);
  const button = picked === null ? undefined : map?.buttons[picked];
  const dead = map?.buttons.filter((b) => b.status === "dead").length ?? 0;
  const label = labels.find((l) => map && button && isLabelOf(l, map, button));

  return (
    <section className="panel" aria-label="Buttons">
      <h2>Buttons</h2>
      <p>
        Red buttons did nothing when clicked. Dashed ones weren't clicked. Pick
        any button to say what it should do and check it again.
      </p>
      <MapControls
        pages={[...new Set(maps.map((m) => m.page))]}
        page={page}
        device={device}
        onPage={(p) => {
          setPage(p);
          setPicked(null);
        }}
        onDevice={(d) => {
          setDevice(d);
          setPicked(null);
        }}
      />
      {map && (
        <>
          <p className="meta">
            {dead} of {map.buttons.length} did nothing
          </p>
          <Picture
            src={`/api/runs/${runId}/screenshots/${map.picture}`}
            map={map}
            picked={button ?? null}
            onPick={(b) => {
              setPicked(map.buttons.indexOf(b));
            }}
          />
        </>
      )}
      {map && button && (
        <Picked
          key={[page, device, picked].join("|")}
          runId={runId}
          map={map}
          button={button}
          before={label?.expected ?? ""}
          onChecked={onChecked}
        />
      )}
      <LabelResults results={labels} />
    </section>
  );
}
