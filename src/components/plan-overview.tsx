"use client";

import {
  ArrowRight,
  ArrowUpRight,
  CalendarDays,
  Check,
  Clock3,
  HeartPulse,
  Leaf,
  LoaderCircle,
  RotateCcw,
  Settings2,
  ShoppingBasket,
  Users,
  Utensils,
} from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { formatQuantity } from "@/lib/plan";
import {
  ALLERGY_LABELS,
  DIET_LABELS,
  type GroceryItem,
  type Household,
  type IngredientCategory,
  type MealPlan,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface Props {
  plan: MealPlan;
  household: Household;
  ingredients: unknown[];
  user: { name: string } | null;
  onOpenPlan: () => void;
  onBack: () => void;
  onReset: () => void;
}

const categoryDot: Record<IngredientCategory, string> = {
  protein: "bg-[#E8B9A9]",
  vegetable: "bg-[#9DBE8F]",
  dairy: "bg-[#E4D6B4]",
  grain: "bg-[#D9C08E]",
  fruit: "bg-[#E7C56B]",
  pantry: "bg-[#B9C6B5]",
};

export function PlanOverview({ plan, household, ingredients, user, onOpenPlan, onBack, onReset }: Props) {
  const [saveState, setSaveState] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const [saveError, setSaveError] = useState("");

  const firstName = user?.name.trim().split(/\s+/)[0];
  const nextMeals = plan.days.slice(0, 3);
  const recipeCards = plan.days.slice(0, 4);
  const todaysMeal = plan.days[0];
  const shoppingPreview = plan.groceries.slice(0, 5);
  const diet = household.diet ?? "omnivore";
  const allergies = household.allergies ?? [];

  async function savePlan() {
    setSaveState("saving");
    setSaveError("");
    try {
      const response = await fetch("/api/plans", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ plan, ingredients, household }),
      });
      const data = (await response.json().catch(() => ({}))) as { error?: string };
      if (!response.ok) throw new Error(data.error ?? "Could not save your plan.");
      setSaveState("saved");
    } catch (cause) {
      setSaveError(cause instanceof Error ? cause.message : "Could not save your plan.");
      setSaveState("error");
    }
  }

  const stats = [
    { icon: Utensils, value: plan.summary.meals, label: "meals planned" },
    { icon: HeartPulse, value: `${plan.summary.avgProtein}g`, label: "protein per meal" },
    { icon: ShoppingBasket, value: plan.summary.groceryItems, label: "things to buy" },
    { icon: Users, value: plan.summary.servings, label: "servings / meal" },
  ];

  return (
    <div className="space-y-5">
      {/* Hero */}
      <section className="relative overflow-hidden rounded-4xl bg-moss px-6 py-8 text-paper sm:px-9 sm:py-10">
        <div
          className="pointer-events-none absolute inset-0 opacity-70"
          style={{
            background:
              "radial-gradient(120% 90% at 85% 10%, rgba(140,168,152,0.45) 0%, rgba(37,74,58,0) 55%), radial-gradient(80% 70% at 10% 100%, rgba(216,178,106,0.16) 0%, rgba(37,74,58,0) 60%)",
          }}
          aria-hidden="true"
        />
        <div className="relative grid gap-8 lg:grid-cols-[minmax(0,1fr)_220px] lg:items-center">
          <div>
            <span className="inline-flex items-center gap-2 rounded-full border border-paper/15 bg-paper/10 px-3 py-1.5 text-[11px] font-semibold uppercase tracking-[0.18em] text-mint">
              <Leaf className="h-3.5 w-3.5" /> Plan ready
            </span>
            <h2 className="mt-5 max-w-lg font-serif text-3xl leading-tight tracking-tight sm:text-[2.6rem]">
              {firstName ? `Hello ${firstName}, your week is plated.` : "Your week is plated."}
            </h2>
            <p className="mt-3 max-w-md text-sm leading-relaxed text-mint/90">
              {plan.summary.meals} {plan.summary.days === 1 ? "meal" : "meals"} for {plan.summary.people}{" "}
              {plan.summary.people === 1 ? "person" : "people"}, cooked around what you already have. Only the gaps
              made it onto the list.
            </p>

            <div className="mt-6 flex flex-wrap items-center gap-2">
              <button type="button" onClick={onOpenPlan} className="btn-light !px-5 !py-2.5 text-xs">
                Open full plan <ArrowRight className="h-4 w-4" />
              </button>
              {user ? (
                <button
                  type="button"
                  onClick={() => void savePlan()}
                  disabled={saveState === "saving" || saveState === "saved"}
                  className="btn !px-5 !py-2.5 text-xs border border-paper/25 text-paper transition-colors hover:bg-paper/10 disabled:opacity-70"
                >
                  {saveState === "saving" ? (
                    <><LoaderCircle className="h-4 w-4 animate-spin" /> Saving…</>
                  ) : saveState === "saved" ? (
                    <><Check className="h-4 w-4" /> Saved</>
                  ) : saveState === "error" ? (
                    "Try again"
                  ) : (
                    "Save to my account"
                  )}
                </button>
              ) : (
                <Link href="/login?next=/app" className="btn !px-5 !py-2.5 text-xs border border-paper/25 text-paper transition-colors hover:bg-paper/10">
                  Log in to save
                </Link>
              )}
            </div>
            {saveError && <p className="mt-3 text-xs font-medium text-[#F3C9B8]" role="alert">{saveError}</p>}
          </div>

          {/* Plate illustration — no stock photography, built from the plan itself. */}
          <div className="relative mx-auto hidden h-52 w-52 lg:block" aria-hidden="true">
            <div className="absolute inset-0 rounded-full border border-paper/15" />
            <div className="absolute inset-4 rounded-full border border-paper/10" />
            <div className="absolute inset-8 grid place-items-center rounded-full bg-cream text-6xl shadow-[0_18px_50px_-20px_rgba(0,0,0,0.55)]">
              {todaysMeal?.recipe.emoji ?? "🥗"}
            </div>
            <span className="absolute -left-6 top-6 rounded-full bg-paper px-3 py-1.5 text-[11px] font-semibold text-moss shadow-card">
              {todaysMeal?.recipe.minutes ?? 20} min
            </span>
            <span className="absolute -bottom-3 right-0 rounded-full bg-gold px-3 py-1.5 text-[11px] font-semibold text-ink shadow-card">
              {todaysMeal?.protein ?? plan.summary.avgProtein}g protein
            </span>
          </div>
        </div>
      </section>

      {/* Stats */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {stats.map((stat) => (
          <div key={stat.label} className="rounded-3xl border border-moss/10 bg-paper p-4">
            <stat.icon className="h-4 w-4 text-moss/60" />
            <p className="mt-3 font-serif text-2xl leading-none text-ink">{stat.value}</p>
            <p className="mt-1.5 text-[11px] text-muted">{stat.label}</p>
          </div>
        ))}
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        {/* On the menu */}
        <section className="panel p-5 sm:p-6 lg:col-span-2">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="field-label">On the menu</p>
              <h3 className="mt-1 font-serif text-2xl text-ink">
                {nextMeals.length > 1 ? "The first three plates" : "The first plate"}
              </h3>
            </div>
            <button type="button" onClick={onOpenPlan} className="inline-flex items-center gap-1 text-xs font-semibold text-moss hover:underline">
              See all <ArrowUpRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="mt-4 divide-y divide-moss/10">
            {nextMeals.map((meal) => (
              <button
                key={`${meal.day}-${meal.recipe.id}`}
                type="button"
                onClick={onOpenPlan}
                className="group flex w-full items-center gap-4 py-3.5 text-left first:pt-0 last:pb-0"
              >
                <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-mint text-xl transition-transform group-hover:-rotate-3">
                  {meal.recipe.emoji}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="flex items-center gap-2 text-[10px] font-bold uppercase tracking-[0.16em] text-clay">
                    {meal.day}
                    <span className="h-1 w-1 rounded-full bg-moss/30" />
                    <span className="inline-flex items-center gap-1 font-medium normal-case tracking-normal text-muted">
                      <Clock3 className="h-3 w-3" /> {meal.recipe.minutes} min
                    </span>
                  </span>
                  <span className="mt-0.5 block truncate font-serif text-lg text-ink">{meal.recipe.name}</span>
                  <span className="mt-0.5 block truncate text-[11px] text-muted">
                    {meal.recipe.ingredients.slice(0, 3).map((item) => item.name).join(" · ")}
                  </span>
                </span>
                <span className="shrink-0 text-right">
                  <span className="block font-serif text-xl text-moss">{meal.protein}<span className="text-xs">g</span></span>
                  <span className="block text-[10px] text-muted">protein</span>
                </span>
                <ArrowRight className="h-4 w-4 shrink-0 text-moss/30 transition-transform group-hover:translate-x-0.5 group-hover:text-moss" />
              </button>
            ))}
          </div>
        </section>

        {/* Shopping list */}
        <section className="panel flex flex-col p-5 sm:p-6">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="field-label">Shopping list</p>
              <h3 className="mt-1 font-serif text-2xl text-ink">You only need</h3>
            </div>
            <span className="rounded-full bg-mint px-2.5 py-1 text-[11px] font-semibold text-moss">
              {plan.summary.groceryItems}
            </span>
          </div>

          {shoppingPreview.length ? (
            <ul className="mt-4 flex-1 space-y-3">
              {shoppingPreview.map((item: GroceryItem) => (
                <li key={`${item.name}-${item.unit}`} className="flex items-center gap-3">
                  <span className={cn("h-2 w-2 shrink-0 rounded-full", categoryDot[item.category] ?? "bg-sage")} />
                  <span className="min-w-0 flex-1 truncate text-sm text-ink">{item.name}</span>
                  <span className="shrink-0 text-xs font-semibold text-moss">{formatQuantity(item.buy, item.unit)}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4 flex-1 rounded-2xl bg-mint/60 p-4 text-xs leading-relaxed text-moss">
              Nothing to buy — everything this plan needs is already in your kitchen.
            </p>
          )}

          <button type="button" onClick={onOpenPlan} className="btn-outline mt-5 w-full !py-2.5 text-xs">
            {plan.groceries.length > shoppingPreview.length ? `See all ${plan.groceries.length} items` : "Open the list"}
          </button>
        </section>

        {/* Recipe cards */}
        <section className="panel p-5 sm:p-6 lg:col-span-2">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="field-label">Recipes this week</p>
              <h3 className="mt-1 font-serif text-2xl text-ink">Cook something new</h3>
            </div>
            <button type="button" onClick={onOpenPlan} className="inline-flex items-center gap-1 text-xs font-semibold text-moss hover:underline">
              Full plan <ArrowUpRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {recipeCards.map((meal) => (
              <button
                key={`card-${meal.recipe.id}`}
                type="button"
                onClick={onOpenPlan}
                className="group flex flex-col rounded-3xl border border-moss/10 bg-cream/50 p-3 text-left transition-colors hover:border-moss/30 hover:bg-cream"
              >
                <span className="grid h-16 w-full place-items-center rounded-2xl bg-mint text-3xl transition-transform group-hover:-rotate-3">
                  {meal.recipe.emoji}
                </span>
                <span className="mt-3 line-clamp-2 min-h-[2.5rem] text-sm font-semibold leading-snug text-ink">
                  {meal.recipe.name}
                </span>
                <span className="mt-1 text-[10px] text-muted">
                  {meal.recipe.minutes} min · {meal.protein}g
                </span>
              </button>
            ))}
          </div>
        </section>

        {/* Plan details */}
        <section className="panel flex flex-col p-5 sm:p-6">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="field-label">Your settings</p>
              <h3 className="mt-1 font-serif text-2xl text-ink">Built for you</h3>
            </div>
            <Settings2 className="h-4 w-4 text-moss/50" />
          </div>

          <dl className="mt-4 flex-1 space-y-2.5 text-sm">
            <div className="flex justify-between gap-3"><dt className="text-muted">Diet</dt><dd className="font-semibold text-ink">{DIET_LABELS[diet]}</dd></div>
            <div className="flex justify-between gap-3"><dt className="text-muted">People</dt><dd className="font-semibold text-ink">{plan.summary.people}</dd></div>
            <div className="flex justify-between gap-3"><dt className="text-muted">Days</dt><dd className="font-semibold text-ink">{plan.summary.days}</dd></div>
            <div className="flex justify-between gap-3"><dt className="text-muted">Servings</dt><dd className="font-semibold text-ink">{plan.summary.servings} / meal</dd></div>
            <div className="flex justify-between gap-3">
              <dt className="inline-flex items-center gap-1.5 text-muted"><CalendarDays className="h-3.5 w-3.5" /> Avoid</dt>
              <dd className="text-right font-semibold text-ink">
                {allergies.length ? allergies.map((item) => ALLERGY_LABELS[item]).join(", ") : "Nothing"}
              </dd>
            </div>
          </dl>

          <div className="mt-5 flex flex-col gap-2">
            <button type="button" onClick={onBack} className="btn-outline w-full !py-2.5 text-xs">
              <Settings2 className="h-3.5 w-3.5" /> Adjust household
            </button>
            <button type="button" onClick={onReset} className="btn w-full !py-2.5 text-xs text-muted transition-colors hover:text-moss">
              <RotateCcw className="h-3.5 w-3.5" /> Start over
            </button>
          </div>
        </section>
      </div>
    </div>
  );
}
