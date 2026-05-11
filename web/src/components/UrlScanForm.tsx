import { FormEvent, useState } from "react";
import { DiscoverCredentials } from "../api";

interface UrlScanFormProps {
  onSubmit: (payload: {
    url: string;
    engine: "auto" | "playwright";
    credentials?: DiscoverCredentials;
    runTests: boolean;
  }) => Promise<void>;
  loading: boolean;
  ui: {
    url: string;
    engine: string;
    run: string;
    running: string;
    placeholder: string;
    credentialsTitle: string;
    email: string;
    password: string;
    emailPlaceholder: string;
    passwordPlaceholder: string;
    runTests: string;
    credentialsHint: string;
  };
}

export function UrlScanForm({ onSubmit, loading, ui }: UrlScanFormProps) {
  const [url, setUrl] = useState("https://theqahub.es");
  const [engine, setEngine] = useState<"auto" | "playwright">("auto");
  const [runTests, setRunTests] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmedEmail = email.trim();
    const trimmedPassword = password.trim();
    await onSubmit({
      url,
      engine,
      runTests,
      credentials:
        trimmedEmail && trimmedPassword
          ? {
              email: trimmedEmail,
              password: trimmedPassword,
            }
          : undefined,
    });
  }

  return (
    <form className="panel scan-form" onSubmit={handleSubmit}>
      <div className="field-group field-url">
        <label htmlFor="url">{ui.url}</label>
        <input
          id="url"
          type="url"
          value={url}
          onChange={(event) => setUrl(event.target.value)}
          placeholder={ui.placeholder}
          required
        />
      </div>
      <div className="field-group field-engine">
        <label htmlFor="engine">{ui.engine}</label>
        <select id="engine" value={engine} onChange={(event) => setEngine(event.target.value as "auto" | "playwright")}>
          <option value="auto">auto</option>
          <option value="playwright">playwright</option>
        </select>
      </div>
      <div className="field-group field-run-tests">
        <label htmlFor="run-tests">{ui.runTests}</label>
        <label className="checkbox-field" htmlFor="run-tests">
          <input
            id="run-tests"
            type="checkbox"
            checked={runTests}
            onChange={(event) => setRunTests(event.target.checked)}
          />
          <span>{ui.runTests}</span>
        </label>
      </div>
      <div className="field-group credentials-group">
        <div className="credentials-header">
          <label>{ui.credentialsTitle}</label>
          <span className="credentials-hint">{ui.credentialsHint}</span>
        </div>
        <div className="credentials-grid">
          <input
            id="test-email"
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder={ui.emailPlaceholder}
            aria-label={ui.email}
          />
          <input
            id="test-password"
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder={ui.passwordPlaceholder}
            aria-label={ui.password}
          />
        </div>
      </div>
      <button className="primary-button" type="submit" disabled={loading}>
        {loading ? ui.running : ui.run}
      </button>
    </form>
  );
}
