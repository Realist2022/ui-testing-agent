import { useState } from "react";
import {
  type Device,
  type Label,
  type PageButton,
  type PageMap,
  postJson,
} from "./types";

export const MAX_LABELS = 5;
const DEVICES: Device[] = ["phone", "desktop"];

type Target = Omit<Label, "expected">;

function same(a: Target, b: Target) {
  return (
    a.device === b.device &&
    a.kind === b.kind &&
    a.name === b.name &&
    a.nth === b.nth
  );
}

const shown = (name: string) => name || "(no name)";

/** The page's picture with a box to click over each of its buttons and links. */
function Picture({
  map,
  device,
  isOn,
  onPick,
}: Readonly<{
  map: PageMap;
  device: Device;
  isOn: (target: Target) => boolean;
  onPick: (target: Target) => void;
}>) {
  const page = map.devices[device];
  return (
    <div className="picture-scroll">
      <div className={`picture ${device}`}>
        <img
          src={`/api/page-maps/${map.id}/${device}`}
          alt={`The page on a ${device} screen`}
          style={{
            aspectRatio: `${String(page.width)} / ${String(page.height)}`,
          }}
        />
        {page.buttons.map((b: PageButton, i) => {
          const target = { device, kind: b.kind, name: b.name, nth: b.nth };
          return (
            <button
              key={i}
              type="button"
              className="box"
              aria-label={`${String(i + 1)}: ${shown(b.name)}, ${b.kind}`}
              aria-pressed={isOn(target)}
              style={{
                left: `${String(b.x)}%`,
                top: `${String(b.y)}%`,
                width: `${String(b.w)}%`,
                height: `${String(b.h)}%`,
              }}
              onClick={() => {
                onPick(target);
              }}
            >
              <span>{i + 1}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}

interface PickerProps {
  url: string;
  labels: Label[];
  onChange: (labels: Label[]) => void;
}

function Picker({ url, labels, onChange }: Readonly<PickerProps>) {
  const [map, setMap] = useState<PageMap | null>(null);
  const [state, setState] = useState<"idle" | "loading" | "failed">("idle");
  const [device, setDevice] = useState<Device>("phone");
  const [target, setTarget] = useState<Target | null>(null);
  const [expected, setExpected] = useState("");

  async function capture() {
    setState("loading");
    try {
      setMap(await postJson<PageMap>("/api/page-maps", { url }));
      setState("idle");
    } catch {
      setState("failed");
    }
  }

  function pick(next: Target) {
    setTarget(next);
    setExpected(labels.find((l) => same(l, next))?.expected ?? "");
  }

  function save() {
    if (!target) return;
    const label = { ...target, expected: expected.trim() };
    const exists = labels.some((l) => same(l, target));
    onChange(
      exists
        ? labels.map((l) => (same(l, target) ? label : l))
        : [...labels, label],
    );
    setTarget(null);
  }

  const editing = target !== null && labels.some((l) => same(l, target));
  const full = labels.length >= MAX_LABELS && !editing;

  return (
    <>
      <p>
        Take a picture of the page, click up to {MAX_LABELS} numbered buttons
        and say what each should do.
      </p>
      <button
        type="button"
        className="primary"
        disabled={!/^https?:\/\/[^\s/]/.test(url) || state === "loading"}
        onClick={() => void capture()}
      >
        {state === "loading" ? "Opening the page…" : "Take a picture"}
      </button>
      {state === "failed" && (
        <p className="failed" role="alert">
          The page couldn't be opened. Check the address and try again.
        </p>
      )}

      {map && (
        <>
          <fieldset className="pills">
            <legend>Screen</legend>
            {DEVICES.map((d) => (
              <label key={d} className="pill">
                <input
                  type="radio"
                  name="screen"
                  checked={device === d}
                  onChange={() => {
                    setDevice(d);
                    setTarget(null);
                  }}
                />
                {d === "phone" ? "Phone" : "Desktop"}
              </label>
            ))}
          </fieldset>
          <Picture
            map={map}
            device={device}
            isOn={(t) =>
              labels.some((l) => same(l, t)) ||
              (target !== null && same(target, t))
            }
            onPick={pick}
          />
        </>
      )}

      {target && full && (
        <p role="status">
          You've picked {MAX_LABELS}. Remove one to pick another.
        </p>
      )}
      {target && !full && (
        <div className="finding expected">
          <label>
            What should "{shown(target.name)}" do?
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
          <div className="actions">
            <button
              type="button"
              className="primary"
              disabled={!expected.trim()}
              onClick={save}
            >
              {editing ? "Save" : "Add"}
            </button>
            <button
              type="button"
              className="quiet"
              onClick={() => {
                setTarget(null);
              }}
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {labels.length > 0 && (
        <ul className="picked" aria-label="Buttons to check">
          {labels.map((label) => (
            <li
              key={[label.device, label.kind, label.name, label.nth].join("|")}
            >
              <strong>{shown(label.name)}</strong> on {label.device}:{" "}
              {label.expected}{" "}
              <button
                type="button"
                className="quiet"
                onClick={() => {
                  onChange(labels.filter((l) => l !== label));
                }}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

/** Lets the user pick buttons on a picture of the page and say what each should do. A new
 * address starts the picture again. */
export function ButtonPicker(props: Readonly<PickerProps>) {
  return (
    <details className="picker">
      <summary>Pick buttons to check (optional)</summary>
      <Picker key={props.url} {...props} />
    </details>
  );
}
