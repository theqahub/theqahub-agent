import { ReactNode } from "react";
import { Language } from "../copy";
import { PanelShell } from "./PanelShell";

interface AdvancedTechnicalDiscoveryPanelProps {
  language: Language;
  children: ReactNode;
}

export function AdvancedTechnicalDiscoveryPanel({
  language,
  children,
}: AdvancedTechnicalDiscoveryPanelProps) {
  return (
    <PanelShell
      storageKey="panel:advanced-technical-discovery"
      className="panel-full"
      title={text(language, "Discovery técnico avanzado", "Advanced Technical Discovery")}
      description={text(
        language,
        "Evidencia secundaria para usuarios avanzados: discovery técnico, runtime, APIs, terceros y señales de soporte.",
        "Secondary evidence for advanced users: technical discovery, runtime, APIs, third parties, and support signals.",
      )}
      defaultOpen={false}
    >
      <div className="advanced-technical-grid">{children}</div>
    </PanelShell>
  );
}

function text(language: Language, es: string, en: string) {
  return language === "es" ? es : en;
}
