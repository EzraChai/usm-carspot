import { useEffect, useState, type FormEvent } from "react";
import { X } from "lucide-react";

interface ComplaintModalProps {
  locationId: number;
  locationName: string;
  bayCode: string;
  onClose: () => void;
  onSubmitted: (complaintId: number) => void;
}

const MAX_IMAGE_BYTES = 8 * 1024 * 1024;

const VIOLATION_OPTIONS = [
  { value: "overtime", label: "Overtime parking" },
  { value: "double_parking", label: "Double parking" },
  { value: "illegal_parking", label: "Illegal parking" },
  { value: "incorrect_occupancy_status", label: "Incorrect occupancy status" },
];

function validateLicensePlate(value: string) {
  return /^[A-Z]{1,3} [0-9]{1,4}$/.test(value)
    ? null
    : "Enter a plate with 1–3 letters, a space, and 1–4 numbers (e.g. ABC 1234).";
}

export default function ComplaintModal({
  locationId,
  locationName,
  bayCode,
  onClose,
  onSubmitted,
}: ComplaintModalProps) {
  const [licensePlate, setLicensePlate] = useState("");
  const [violationType, setViolationType] = useState("overtime");
  const [evidence, setEvidence] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [licensePlateError, setLicensePlateError] = useState<string | null>(
    null,
  );

  useEffect(() => {
    if (!evidence) {
      setPreviewUrl(null);
      return;
    }

    const url = URL.createObjectURL(evidence);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [evidence]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const plateError = validateLicensePlate(licensePlate);
    setLicensePlateError(plateError);
    if (plateError) return;

    if (!evidence) {
      setError("Choose a car photo to attach as evidence.");
      return;
    }

    const formData = new FormData();
    formData.set("location_id", String(locationId));
    formData.set("bay_code", bayCode);
    formData.set("license_plate", licensePlate);
    formData.set("violation_type", violationType);
    formData.set("evidence", evidence);

    try {
      setSubmitting(true);
      setError(null);

      const response = await fetch("/violations/complaints", {
        method: "POST",
        body: formData,
      });
      const responseBody = await response.text();
      let result: Record<string, unknown> | null = null;
      if (responseBody) {
        try {
          const parsed: unknown = JSON.parse(responseBody);
          if (
            typeof parsed === "object" &&
            parsed !== null &&
            !Array.isArray(parsed)
          ) {
            result = parsed as Record<string, unknown>;
          }
        } catch (parseError) {
          if (!(parseError instanceof SyntaxError)) throw parseError;
          if (!response.ok) {
            throw new Error(`Submission failed (${response.status}).`);
          }
          throw new Error("The server returned an invalid complaint response.");
        }
      }

      if (!response.ok) {
        const detail =
          typeof result?.detail === "string"
            ? result.detail
            : `Submission failed (${response.status}).`;
        throw new Error(detail);
      }
      if (typeof result?.id !== "number") {
        throw new Error("The server returned an invalid complaint response.");
      }

      onSubmitted(result.id);
    } catch (submitError) {
      setError(
        submitError instanceof Error
          ? submitError.message
          : "Unable to submit the complaint.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-[1200] flex items-center justify-center bg-slate-950/55 p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !submitting) onClose();
      }}
    >
      <section
        aria-labelledby="complaint-title"
        aria-modal="true"
        className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl bg-white p-5 shadow-2xl sm:p-6"
        role="dialog"
      >
        <header className="mb-5 flex items-start justify-between gap-4">
          <div>
            <h2
              id="complaint-title"
              className="text-lg font-bold text-slate-900"
            >
              Report a parking violation
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              {locationName} · Bay {bayCode}
            </p>
          </div>
          <button
            aria-label="Close complaint form"
            className="rounded-lg p-1 text-slate-500 hover:bg-slate-100"
            disabled={submitting}
            onClick={onClose}
            type="button"
          >
            <X className="h-5 w-5" />
          </button>
        </header>

        <form className="space-y-4" onSubmit={handleSubmit}>
          <label className="block space-y-1.5 text-sm font-medium text-slate-700">
            <span className="block">
              Car plate number
              <span
                aria-hidden="true"
                className="ml-1 font-semibold text-red-600"
              >
                *
              </span>
            </span>
            <input
              autoComplete="off"
              aria-describedby={
                licensePlateError ? "license-plate-error" : undefined
              }
              aria-invalid={licensePlateError !== null}
              className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm uppercase outline-none focus:border-[#0B6E4F] focus:ring-2 focus:ring-emerald-100"
              maxLength={8}
              onChange={(event) => {
                const value = event.target.value.toUpperCase();
                setLicensePlate(value);
                if (licensePlateError) {
                  setLicensePlateError(validateLicensePlate(value));
                }
              }}
              onBlur={() =>
                setLicensePlateError(validateLicensePlate(licensePlate))
              }
              placeholder="e.g. PAA 1234"
              required
              value={licensePlate}
            />
            {licensePlateError && (
              <span
                className="block text-xs font-normal text-rose-700"
                id="license-plate-error"
                role="alert"
              >
                {licensePlateError}
              </span>
            )}
          </label>

          <label className="block space-y-1.5 text-sm font-medium text-slate-700">
            <span className="block">
              Violation
              <span
                aria-hidden="true"
                className="ml-1 font-semibold text-red-600"
              >
                *
              </span>
            </span>
            <select
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm outline-none focus:border-[#0B6E4F] focus:ring-2 focus:ring-emerald-100"
              aria-describedby={
                violationType === "incorrect_occupancy_status"
                  ? "occupancy-mismatch-help"
                  : undefined
              }
              required
              onChange={(event) => setViolationType(event.target.value)}
              value={violationType}
            >
              {VIOLATION_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
            {violationType === "incorrect_occupancy_status" && (
              <span
                className="block text-xs font-normal text-slate-500"
                id="occupancy-mismatch-help"
              >
                Choose this if a bay has no car but shows occupied, or has a car
                but shows available.
              </span>
            )}
          </label>

          <label className="block space-y-1.5 text-sm font-medium text-slate-700">
            <span className="block">
              Car photo
              <span
                aria-hidden="true"
                className="ml-1 font-semibold text-red-600"
              >
                *
              </span>
            </span>
            <input
              accept="image/jpeg,image/png,image/webp"
              className="block w-full rounded-lg border border-slate-300 p-2 text-xs file:mr-3 file:rounded-md file:border-0 file:bg-emerald-50 file:px-3 file:py-2 file:font-semibold file:text-[#0B6E4F]"
              onChange={(event) => {
                const file = event.target.files?.[0] ?? null;
                if (file && file.size > MAX_IMAGE_BYTES) {
                  setEvidence(null);
                  setError("Car photo must be 8 MB or smaller.");
                  event.target.value = "";
                  return;
                }
                setError(null);
                setEvidence(file);
              }}
              required
              type="file"
            />
            <span className="block text-[11px] font-normal text-slate-500">
              JPEG, PNG, or WebP · maximum 8 MB
            </span>
          </label>

          {previewUrl && (
            <img
              alt={`Evidence for bay ${bayCode}`}
              className="max-h-48 w-full rounded-lg border border-slate-200 object-contain"
              src={previewUrl}
            />
          )}

          {error && (
            <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
              {error}
            </p>
          )}

          <div className="flex justify-end gap-2 pt-1">
            <button
              className="rounded-lg border hover:cursor-pointer border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              disabled={submitting}
              onClick={onClose}
              type="button"
            >
              Cancel
            </button>
            <button
              className="rounded-lg bg-[#0B6E4F] hover:cursor-pointer px-4 py-2 text-sm font-semibold text-white hover:bg-[#09583F] disabled:cursor-not-allowed disabled:opacity-60"
              disabled={submitting}
              type="submit"
            >
              {submitting ? "Submitting…" : "Submit complaint"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
