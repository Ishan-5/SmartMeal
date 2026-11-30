export type IngredientCategory =
  | "protein"
  | "vegetable"
  | "dairy"
  | "grain"
  | "fruit"
  | "pantry";

export interface Ingredient {
  name: string;
  quantity: number;
  unit: string;
  confidence?: number;
  category?: IngredientCategory;
}

export type PortionSize = "small" | "regular" | "large";
export type PlanFocus = "protein" | "balanced" | "quick";

export const DIET_OPTIONS = ["omnivore", "vegetarian", "vegan", "gluten-free"] as const;
export type DietPreference = (typeof DIET_OPTIONS)[number];

export const ALLERGY_OPTIONS = [
  "dairy",
  "eggs",
  "gluten",
  "nuts",
  "soy",
  "fish",
  "shellfish",
] as const;
export type Allergy = (typeof ALLERGY_OPTIONS)[number];

export const DIET_LABELS: Record<DietPreference, string> = {
  omnivore: "Everything",
  vegetarian: "Vegetarian",
  vegan: "Vegan",
  "gluten-free": "Gluten-free",
};

export const ALLERGY_LABELS: Record<Allergy, string> = {
  dairy: "Dairy",
  eggs: "Eggs",
  gluten: "Gluten",
  nuts: "Nuts",
  soy: "Soy",
  fish: "Fish",
  shellfish: "Shellfish",
};

export interface Household {
  people: number;
  portions: PortionSize;
  days: number;
  focus: PlanFocus;
  diet: DietPreference;
  allergies: Allergy[];
}

export interface RecipeIngredient {
  name: string;
  quantity: number;
  unit: string;
}

export interface Recipe {
  id: string;
  name: string;
  protein: number;
  minutes: number;
  emoji: string;
  tags: string[];
  videoUrl?: string;
  ingredients: RecipeIngredient[];
  steps: string[];
}

export interface PlannedMeal {
  day: string;
  recipe: Recipe;
  servings: number;
  protein: number;
}

export interface GroceryItem {
  name: string;
  unit: string;
  need: number;
  have: number;
  buy: number;
  category: IngredientCategory;
}

export interface MealPlan {
  days: PlannedMeal[];
  groceries: GroceryItem[];
  usedIngredients: string[];
  summary: {
    meals: number;
    avgProtein: number;
    groceryItems: number;
    people: number;
    days: number;
    servings: number;
    diet: DietPreference;
    allergies: Allergy[];
  };
  createdAt: string;
}
