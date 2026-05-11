import { useEffect, useMemo, useState } from "react";
import { GeneratedTestSuite, TestRunResult } from "../api";
import { Language } from "../copy";
import { GeneratedSnippet } from "../lib/qa-report";
import { PanelShell } from "./PanelShell";

interface GeneratedTestsPanelProps {
  snippets: GeneratedSnippet[];
  generatedSuite?: GeneratedTestSuite | null;
  testRun?: TestRunResult | null;
  language: Language;
}

type ViewFile = {
  id: string;
  suiteName: string;
  title: string;
  description: string;
  code: string;
  fileName?: string;
  testCount?: number;
  isHelper?: boolean;
};

export function GeneratedTestsPanel({
  snippets,
  generatedSuite,
  testRun,
  language,
}: GeneratedTestsPanelProps) {
  const files = useMemo<ViewFile[]>(() => {
    if (generatedSuite?.files?.length) {
      return generatedSuite.files.map((file) => ({
        id: file.relative_path,
        suiteName: file.suite_name,
        title: file.file_name,
        description: file.description,
        code: file.content,
        fileName: file.file_name,
        testCount: file.test_names.length,
        isHelper: file.file_name === "conftest.py",
      }));
    }

    return snippets.map((snippet) => ({
      id: snippet.id,
      suiteName: snippet.suiteName,
      title: snippet.title,
      description: snippet.description,
      code: snippet.code,
    }));
  }, [generatedSuite, snippets]);

  const [openId, setOpenId] = useState<string | null>(files[0]?.id ?? null);

  useEffect(() => {
    setOpenId(files[0]?.id ?? null);
  }, [files]);

  async function copyCode(code: string) {
    await navigator.clipboard.writeText(code);
  }

  function downloadFile(fileName: string, code: string) {
    const blob = new Blob([code], { type: "text/x-python;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = fileName;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <PanelShell
      storageKey="panel:generated-tests"
      className="panel-full"
      title={text(language, "Tests Playwright generados", "Generated Playwright Tests")}
      description={text(
        language,
        "Snippets plausibles y accionables para arrancar suites reales desde las señales descubiertas.",
        "Plausible and actionable snippets to start real suites from the discovered signals.",
      )}
      count={files.length}
    >
      {generatedSuite ? (
        <section className="test-suite-summary">
          <div className="test-suite-summary-head">
            <div>
              <span className="section-kicker">{text(language, "Suite generada", "Generated suite")}</span>
              <h3>{text(language, "Suite Playwright Python lista para revisar", "Playwright Python suite ready for review")}</h3>
              <p className="muted content-wrap">
                {generatedSuite.generation_mode === "llm"
                  ? text(
                      language,
                      "Generación asistida por LLM con archivos listos para pytest.",
                      "LLM-assisted generation with pytest-ready files.",
                    )
                  : text(
                      language,
                      "Generación heurística local como fallback ejecutable.",
                      "Local heuristic generation as an executable fallback.",
                    )}
              </p>
            </div>
            <div className="badge-row">
              <span className="small-badge">{generatedSuite.framework}</span>
              <span className="small-badge">{generatedSuite.language}</span>
              <span className="small-badge">{generatedSuite.generation_mode}</span>
              {generatedSuite.provider ? <span className="small-badge">{generatedSuite.provider}</span> : null}
            </div>
          </div>
          <div className="test-suite-meta-grid">
            <div className="test-suite-meta-card">
              <span>{text(language, "Base URL", "Base URL")}</span>
              <strong>{generatedSuite.base_url}</strong>
            </div>
            <div className="test-suite-meta-card">
              <span>{text(language, "Comando sugerido", "Suggested command")}</span>
              <strong className="content-wrap">{generatedSuite.suggested_command}</strong>
            </div>
            <div className="test-suite-meta-card">
              <span>{text(language, "Artefactos", "Artifacts")}</span>
              <strong className="content-wrap">{generatedSuite.artifacts_dir}</strong>
            </div>
          </div>
          {generatedSuite.warnings.length ? (
            <ul className="compact-list test-suite-warnings">
              {generatedSuite.warnings.map((warning, index) => (
                <li key={`${warning}-${index}`}>{warning}</li>
              ))}
            </ul>
          ) : null}
        </section>
      ) : null}

      {testRun ? (
        <section className={`test-run-summary ${testRun.success ? "success" : "failure"}`}>
          <div className="test-run-summary-head">
            <div>
              <span className="section-kicker">{text(language, "Ejecución", "Execution")}</span>
              <h3>
                {testRun.success
                  ? text(language, "Suite ejecutada correctamente", "Suite executed successfully")
                  : text(language, "Suite ejecutada con fallos", "Suite executed with failures")}
              </h3>
            </div>
            <span className={`small-badge ${testRun.success ? "badge-success" : "badge-danger"}`}>
              {testRun.success ? text(language, "OK", "OK") : text(language, "Falló", "Failed")}
            </span>
          </div>
          <div className="test-run-metrics">
            <div className="test-run-metric">
              <span>{text(language, "Total", "Total")}</span>
              <strong>{testRun.total_tests}</strong>
            </div>
            <div className="test-run-metric">
              <span>{text(language, "Pasados", "Passed")}</span>
              <strong>{testRun.passed_tests}</strong>
            </div>
            <div className="test-run-metric">
              <span>{text(language, "Fallados", "Failed")}</span>
              <strong>{testRun.failed_tests}</strong>
            </div>
            <div className="test-run-metric">
              <span>{text(language, "Omitidos", "Skipped")}</span>
              <strong>{testRun.skipped_tests}</strong>
            </div>
            <div className="test-run-metric">
              <span>{text(language, "Duración", "Duration")}</span>
              <strong>{`${testRun.duration_seconds.toFixed(2)}s`}</strong>
            </div>
            <div className="test-run-metric">
              <span>{text(language, "Código", "Exit code")}</span>
              <strong>{testRun.return_code ?? "-"}</strong>
            </div>
          </div>
          {testRun.failures.length ? (
            <div className="stack-list">
              {testRun.failures.map((failure) => (
                <article className="list-card" key={`${failure.file_path}-${failure.test_name}`}>
                  <h3>{failure.test_name}</h3>
                  <p className="muted content-wrap">{failure.message}</p>
                  {failure.screenshot_path ? (
                    <p className="muted content-wrap">
                      {text(language, "Screenshot", "Screenshot")}: {failure.screenshot_path}
                    </p>
                  ) : null}
                </article>
              ))}
            </div>
          ) : null}
        </section>
      ) : null}

      <section className="generated-tests-files-block">
        <div className="generated-tests-files-head">
          <div>
            <span className="section-kicker">{text(language, "Archivos de la suite", "Suite files")}</span>
            <h3>{text(language, "Explora cada archivo generado", "Explore each generated file")}</h3>
            <p className="muted">
              {text(
                language,
                "Pasa el ratón y haz clic para desplegar el código y ver qué cubre cada pieza.",
                "Hover and click to expand the code and see what each piece covers.",
              )}
            </p>
          </div>
          <span className="small-badge">
            {files.length} {text(language, "archivos", "files")}
          </span>
        </div>

      <div className="stack-list generated-tests-files">
        {files.map((file) => {
          const open = openId === file.id;
          return (
            <article className="list-card code-card" key={file.id}>
              <button className="panel-toggle code-card-toggle" onClick={() => setOpenId(open ? null : file.id)} type="button">
                <div className="code-card-header">
                  <div className="code-card-copy">
                    <span className="section-kicker">{file.suiteName}</span>
                    <h3>{file.title}</h3>
                    <p className="muted content-wrap">{file.description}</p>
                    <p className="code-card-hint">
                      {file.isHelper
                        ? text(language, "Archivo auxiliar de fixtures y soporte.", "Helper file with fixtures and support code.")
                        : text(language, "Haz clic para ver el detalle de los tests generados.", "Click to inspect the generated tests in detail.")}
                    </p>
                  </div>
                  <div className="code-card-actions">
                    {typeof file.testCount === "number" ? (
                      <span className="small-badge">
                        {file.testCount} {text(language, "tests", "tests")}
                      </span>
                    ) : null}
                    {file.isHelper ? (
                      <span className="small-badge">
                        {text(language, "Soporte", "Support")}
                      </span>
                    ) : null}
                    <span className={`small-badge code-card-cta ${open ? "expanded" : ""}`}>
                      {open ? text(language, "Ocultar código", "Hide code") : text(language, "Ver código", "View code")}
                    </span>
                  </div>
                </div>
              </button>
              {open ? (
                <div className="code-snippet-block">
                  <div className="code-toolbar">
                    <span className="small-badge">Playwright</span>
                    <div className="badge-row">
                      {file.fileName ? (
                        <button className="text-button" onClick={() => downloadFile(file.fileName as string, file.code)} type="button">
                          {text(language, "Descargar", "Download")}
                        </button>
                      ) : null}
                      <button className="text-button" onClick={() => copyCode(file.code)} type="button">
                        {text(language, "Copiar", "Copy")}
                      </button>
                    </div>
                  </div>
                  <pre className="code-snippet"><code>{file.code}</code></pre>
                </div>
              ) : null}
            </article>
          );
        })}
      </div>
      </section>
    </PanelShell>
  );
}

function text(language: Language, es: string, en: string) {
  return language === "es" ? es : en;
}
