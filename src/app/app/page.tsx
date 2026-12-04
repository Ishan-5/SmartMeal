"use client";

import Link from "next/link";
import { ArrowLeft, Check, Leaf, LoaderCircle, LockKeyhole, ScanLine, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";

import { AccountMenu } from "@/components/account-menu";
import { HouseholdStep } from "@/components/household-step";
import { PlanOverview } from "@/components/plan-overview";
import { PlanStep } from "@/components/plan-step";
import { SavedPlans } from "@/components/saved-plans";
import { ScanStep } from "@/components/scan-step";
import { DEFAULT_HOUSEHOLD, servingCount } from "@/lib/plan";
import type { AiMode } from "@/lib/ai";
import { ALLERGY_LABELS, DIET_LABELS, type Household, type Ingredient, type MealPlan } from "@/lib/types";
import { cn } from "@/lib/utils";

type Step = 1 | 2 | 3;
type ServiceState = "checking" | "waking" | "ready" | "demo" | "offline";

const serviceBadge: Record<ServiceState, { label: string; tone: string }> = {
  checking: { label: "Connecting…", tone: "bg-sand text-moss" },
  waking: { label: "Waking the kitchen…", tone: "bg-sand text-moss" },
  ready: { label: "AI ready", tone: "bg-mint text-moss" },
  demo: { label: "Local mode", tone: "bg-sand text-moss" },
  offline: { label: "Service unavailable", tone: "bg-clay/15 text-clay" },
};

const stepLabels = [
  { number: 1, label: "Scan", hint: "Your ingredients" },
  { number: 2, label: "Set", hint: "Your household" },
  { number: 3, label: "Plan", hint: "Your week" },
];

export default function WorkspacePage() {
  const [step, setStep] = useState<Step>(1);
  const [ingredients, setIngredients] = useState<Ingredient[]>([]);
  const [preview, setPreview] = useState<string | null>(null);
  const [mode, setMode] = useState<AiMode | null>(null);
  const [note, setNote] = useState("");
  const [household, setHousehold] = useState<Household>(DEFAULT_HOUSEHOLD);
  const [plan, setPlan] = useState<MealPlan | null>(null);
  const [planView, setPlanView] = useState<"overview" | "detail">("overview");
  const [generating, setGenerating] = useState(false);
  const [slowGenerate, setSlowGenerate] = useState(false);
  const [error, setError] = useState("");
  const [user, setUser] = useState<{ name: string; email: string } | null>(null);
  const [checkingSession, setCheckingSession] = useState(true);
  const [hydrated, setHydrated] = useState(false);
  const [service, setService] = useState<ServiceState>("checking");
  const [statusAttempt, setStatusAttempt] = useState(0);

  // Keep the current session in this browser so a refresh never loses the work.
  useEffect(() => {
    try {
      const raw = localStorage.getItem("smartmeal-workspace");
      if (raw) {
        const saved = JSON.parse(raw) as Partial<{
          step: Step;
          ingredients: Ingredient[];
          preview: string | null;
          mode: AiMode | null;
          note: string;
          household: Household;
          plan: MealPlan | null;
        }>;
        if (saved.ingredients?.length) setIngredients(saved.ingredients);
        if (saved.preview && saved.preview.length < 700_000) setPreview(saved.preview);
        if (saved.mode) setMode(saved.mode);
        if (saved.note) setNote(saved.note);
        if (saved.household) {
          setHousehold({
            ...DEFAULT_HOUSEHOLD,
            ...saved.household,
            diet: saved.household.diet ?? DEFAULT_HOUSEHOLD.diet,
            allergies: saved.household.allergies ?? [],
          });
        }
        if (saved.plan) {
          setPlan(saved.plan);
          setStep(3);
        } else if (saved.step === 2) {
          setStep(2);
        }
      }
    } catch {
      // A corrupt or unavailable store should never block the app.
    }
    setHydrated(true);
  }, []);

  useEffect(() => {
    if (!hydrated) return;
    try {
      localStorage.setItem(
        "smartmeal-workspace",
        JSON.stringify({
          step,
          ingredients,
          preview: preview && preview.length < 700_000 ? preview : null,
          mode,
          note,
          household,
          plan,
        }),
      );
    } catch {
      // Browsers can reject large photos; the app still works in memory.
    }
  }, [hydrated, step, ingredients, preview, mode, note, household, plan]);

  // Pinging status on load also wakes a sleeping free-tier backend before the
  // first scan or plan request, so the flow feels immediate.
  useEffect(() => {
    let cancelled = false;
    const wakeTimer = setTimeout(() => {
      if (!cancelled) setService((current) => (current === "checking" ? "waking" : current));
    }, 5000);

    async function check() {
      try {
        const response = await fetch("/api/status", { cache: "no-store" });
        const data = (await response.json().catch(() => ({}))) as { ok?: boolean; demoMode?: boolean };
        if (cancelled) return;
        setService(!response.ok || !data.ok ? "offline" : data.demoMode ? "demo" : "ready");
      } catch {
        if (!cancelled) setService("offline");
      } finally {
        clearTimeout(wakeTimer);
      }
    }

    void check();
    return () => {
      cancelled = true;
      clearTimeout(wakeTimer);
    };
  }, [statusAttempt]);

  useEffect(() => {
    let cancelled = false;

    async function loadSession() {
      for (let attempt = 0; attempt < 2; attempt += 1) {
        try {
          const response = await fetch("/api/auth/me", { cache: "no-store" });
          if (!response.ok) throw new Error("Session unavailable");
          const data = (await response.json()) as { user?: { name: string; email: string } | null };
          if (!cancelled) setUser(data.user ?? null);
          return;
        } catch {
          if (attempt === 0) await new Promise((resolve) => setTimeout(resolve, 1500));
        }
      }
    }

    void loadSession().finally(() => {
      if (!cancelled) setCheckingSession(false);
    });

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!generating) {
      setSlowGenerate(false);
      return;
    }
    const timer = setTimeout(() => setSlowGenerate(true), 9000);
    return () => clearTimeout(timer);
  }, [generating]);

  async function requestPlan(): Promise<Response> {
    return fetch("/api/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ingredients, household }),
    });
  }

  async function generate() {
    setGenerating(true);
    setError("");
    try {
      let response = await requestPlan();
      // A sleeping host can swallow the first request; the retry lands on a
      // warm instance instead of making the user start over.
      if ([502, 503, 504].includes(response.status)) {
        await new Promise((resolve) => setTimeout(resolve, 1500));
        response = await requestPlan();
      }
      const data = (await response.json()) as { plan?: MealPlan; mode?: AiMode; note?: string; error?: string };
      if (!response.ok || !data.plan) throw new Error(data.error ?? "Could not build your plan.");
      setPlan(data.plan);
      setMode(data.mode ?? "demo");
      setNote(data.note ?? "");
      setStep(3);
      setPlanView("overview");
      setService("ready");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Something went wrong.");
    } finally {
      setGenerating(false);
    }
  }

  function reset() {
    setStep(1);
    setIngredients([]);
    setPreview(null);
    setMode(null);
    setNote("");
    setPlan(null);
    setPlanView("overview");
    setError("");
    try {
      localStorage.removeItem("smartmeal-workspace");
    } catch {
      // Nothing to clear if storage is unavailable.
    }
  }

  function loadSaved(detail: { plan: MealPlan; ingredients: Ingredient[]; household: Household }) {
    setPlan(detail.plan);
    setIngredients(detail.ingredients ?? []);
    setHousehold({
      ...DEFAULT_HOUSEHOLD,
      ...detail.household,
      diet: detail.household?.diet ?? DEFAULT_HOUSEHOLD.diet,
      allergies: detail.household?.allergies ?? [],
    });
    setMode(detail.plan.days.some((meal) => meal.recipe.id.startsWith("ai-meal")) ? "ai" : "demo");
    setNote("");
    setStep(3);
    setPlanView("overview");
  }

  const overviewActive = step === 3 && Boolean(plan) && planView === "overview";

  return (
    <div className="min-h-screen bg-cream">
      <header className="sticky top-0 z-40 border-b border-moss/10 bg-cream/85 backdrop-blur-xl">
        <div className="shell flex h-[70px] items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Link href="/" className="grid h-9 w-9 place-items-center rounded-xl bg-moss text-paper" aria-label="SmartMeal home">
              <Leaf className="h-[18px] w-[18px]" />
            </Link>
            <div>
              <Link href="/" className="font-serif text-lg font-semibold leading-none">SmartMeal</Link>
              <p className="mt-1 text-[10px] uppercase tracking-[0.16em] text-muted">Workspace</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/" className="hidden text-sm font-medium text-muted hover:text-moss sm:block">
              <span className="inline-flex items-center gap-1.5"><ArrowLeft className="h-4 w-4" /> Back to site</span>
            </Link>
            {checkingSession ? (
              <div className="h-9 w-20 animate-pulse rounded-full bg-mint/50" aria-hidden="true" />
            ) : user ? (
              <div className="flex items-center gap-2">
                <SavedPlans onLoad={loadSaved} />
                <AccountMenu user={user} />
              </div>
            ) : (
              <Link href="/login?next=/app" className="btn-outline !px-4 !py-2 text-xs">Log in</Link>
            )}
          </div>
        </div>
      </header>

      <main id="main-content" className="shell py-10 lg:py-14">
        <div className="flex flex-wrap items-end justify-between gap-6">
          <div>
            <p className="eyebrow"><Sparkles className="h-3.5 w-3.5" /> Your kitchen, organised</p>
            <h1 className="mt-5 font-serif text-3xl leading-tight tracking-tight sm:text-4xl">From photo to plan, in three steps.</h1>
            <p className="muted-text mt-3 max-w-xl text-sm">Scan your kitchen, set your household, and get a week of meals built around what you already have.</p>
          </div>
          <div className="flex items-center gap-2">
            <span className={cn("rounded-full px-3 py-1.5 text-[11px] font-semibold", serviceBadge[service].tone)}>
              {serviceBadge[service].label}
            </span>
            {service === "offline" && (
              <button
                type="button"
                onClick={() => {
                  setService("checking");
                  setStatusAttempt((attempt) => attempt + 1);
                }}
                className="text-[11px] font-semibold text-moss underline underline-offset-2"
              >
                Retry
              </button>
            )}
          </div>
        </div>

        {/* Stepper */}
        <div className="mt-10 grid grid-cols-3 gap-2 sm:gap-4">
          {stepLabels.map((item) => {
            const active = step === item.number;
            const complete = step > item.number;
            return (
              <button
                key={item.number}
                type="button"
                disabled={item.number > step}
                onClick={() => setStep(item.number as Step)}
                aria-current={active ? "step" : undefined}
                className={cn(
                  "flex items-center gap-3 rounded-2xl border px-3 py-3 text-left transition-all sm:px-5",
                  active ? "border-moss bg-paper shadow-card" : complete ? "border-moss/20 bg-mint/40" : "border-moss/10 bg-cream/50 opacity-60",
                )}
              >
                <span className={cn(
                  "grid h-9 w-9 shrink-0 place-items-center rounded-xl text-xs font-bold",
                  complete ? "bg-moss text-paper" : active ? "bg-mint text-moss" : "bg-sand text-muted",
                )}>
                  {complete ? <Check className="h-4 w-4" /> : item.number}
                </span>
                <span className="min-w-0">
                  <span className="block truncate text-sm font-semibold text-ink">{item.label}</span>
                  <span className="hidden truncate text-[11px] text-muted sm:block">{item.hint}</span>
                </span>
              </button>
            );
          })}
        </div>

        {step === 3 && plan && (
          <div className="mt-8 inline-flex items-center gap-1 rounded-full border border-moss/10 bg-paper p-1" role="group" aria-label="Plan view">
            {([
              { id: "overview", label: "Overview" },
              { id: "detail", label: "Meals & list" },
            ] as const).map((tab) => (
              <button
                key={tab.id}
                type="button"
                aria-pressed={planView === tab.id}
                onClick={() => setPlanView(tab.id)}
                className={cn(
                  "rounded-full px-4 py-2 text-xs font-semibold transition-colors",
                  planView === tab.id ? "bg-moss text-paper" : "text-muted hover:text-moss",
                )}
              >
                {tab.label}
              </button>
            ))}
          </div>
        )}

        <div className={cn("mt-6 grid gap-6", !overviewActive && "lg:grid-cols-[minmax(0,1fr)_300px]")}>
          <section className={cn(!overviewActive && "panel p-5 sm:p-8")}>
            {error && (
              <div className="mb-6 rounded-2xl border border-clay/30 bg-clay/5 px-4 py-3 text-sm text-clay" role="alert">{error}</div>
            )}
            {step === 1 && (
              <ScanStep
                ingredients={ingredients}
                setIngredients={setIngredients}
                preview={preview}
                setPreview={setPreview}
                mode={mode}
                setMode={setMode}
                note={note}
                setNote={setNote}
                onNext={() => setStep(2)}
              />
            )}
            {step === 2 && (
              <HouseholdStep
                household={household}
                setHousehold={setHousehold}
                ingredientCount={ingredients.length}
                onBack={() => setStep(1)}
                onGenerate={() => void generate()}
                loading={generating}
              />
            )}
            {step === 3 && plan && (
              planView === "overview" ? (
                <PlanOverview
                  plan={plan}
                  household={household}
                  ingredients={ingredients}
                  user={user}
                  onOpenPlan={() => setPlanView("detail")}
                  onBack={() => setStep(2)}
                  onReset={reset}
                />
              ) : (
                <PlanStep
                  plan={plan}
                  household={household}
                  ingredients={ingredients}
                  mode={mode}
                  note={note}
                  user={user}
                  onBack={() => setStep(2)}
                  onReset={reset}
                />
              )
            )}
          </section>

          {!overviewActive && (
          <aside className="space-y-4">
            <div className="panel overflow-hidden">
              {preview ? (
                <img src={preview} alt="Your ingredient photo" className="h-36 w-full object-cover" />
              ) : (
                <div className="grid h-36 place-items-center bg-mint/50 text-moss"><ScanLine className="h-8 w-8 opacity-40" /></div>
              )}
              <div className="p-5">
                <p className="field-label">Your snapshot</p>
                <div className="mt-3 space-y-2.5 text-sm">
                  <div className="flex justify-between gap-3"><span className="text-muted">Ingredients</span><span className="font-semibold text-ink">{ingredients.length}</span></div>
                  <div className="flex justify-between gap-3"><span className="text-muted">Household</span><span className="font-semibold text-ink">{household.people} {household.people === 1 ? "person" : "people"}</span></div>
                  <div className="flex justify-between gap-3"><span className="text-muted">Servings / meal</span><span className="font-semibold text-ink">{servingCount(household)}</span></div>
                  <div className="flex justify-between gap-3"><span className="text-muted">Days</span><span className="font-semibold text-ink">{household.days}</span></div>
                  <div className="flex justify-between gap-3"><span className="text-muted">Diet</span><span className="font-semibold text-ink">{DIET_LABELS[household.diet ?? "omnivore"]}</span></div>
                  {(household.allergies ?? []).length > 0 && (
                    <div className="flex justify-between gap-3">
                      <span className="text-muted">Avoid</span>
                      <span className="font-semibold text-ink">
                        {(household.allergies ?? []).map((item) => ALLERGY_LABELS[item]).join(", ")}
                      </span>
                    </div>
                  )}
                  <div className="flex justify-between gap-3"><span className="text-muted">Plan ready</span><span className="font-semibold text-ink">{plan ? "Yes" : "Not yet"}</span></div>
                </div>
              </div>
            </div>

            <div className="rounded-3xl border border-moss/10 bg-mint/40 p-5">
              <p className="font-serif text-lg text-moss">A calmer way to plan</p>
              <ol className="mt-3 space-y-3 text-xs leading-relaxed text-muted">
                <li><span className="font-bold text-ink">01</span> Scan what is already in your kitchen.</li>
                <li><span className="font-bold text-ink">02</span> Tell us your people, portions and days.</li>
                <li><span className="font-bold text-ink">03</span> Cook the plan, buy only the gaps.</li>
              </ol>
            </div>

            <div className="flex items-start gap-3 rounded-3xl border border-moss/10 bg-paper p-5">
              <LockKeyhole className="mt-0.5 h-4 w-4 shrink-0 text-moss" />
              <p className="text-xs leading-relaxed text-muted">
                Your photo is resized in your browser before it is sent. Nothing is stored against an account unless you choose to save a plan.
              </p>
            </div>
          </aside>
          )}
        </div>
      </main>

      {generating && (
        <div className="fixed inset-0 z-[70] grid place-items-center bg-ink/30 px-5 backdrop-blur-sm" role="status" aria-live="polite">
          <div className="panel max-w-sm p-8 text-center">
            <LoaderCircle className="mx-auto h-8 w-8 animate-spin text-moss" />
            <p className="mt-5 font-serif text-2xl text-ink">{slowGenerate ? "Waking the kitchen…" : "Building your week…"}</p>
            <p className="muted-text mt-2 text-sm">
              {slowGenerate
                ? "The free backend was asleep. It is starting up and will finish this plan automatically."
                : "The AI is choosing meals and checking your quantities. This usually takes a few seconds."}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
