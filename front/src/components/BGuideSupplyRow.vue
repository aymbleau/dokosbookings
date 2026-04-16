<script setup lang="ts">
import { computed } from "vue";

export interface Supply {
	name?: string;
	item_name: string;
	supply_type: "Material" | "Tool" | "Consumable";
	quantity?: number;
	unit?: string;
	optional?: boolean;
	notes?: string;
	step?: string;
	step_idx?: number;
}

const props = defineProps<{ supply: Supply; readonly?: boolean }>();
const emit = defineEmits<{
	(e: "update", value: Supply): void;
	(e: "remove"): void;
}>();

const typeColors = {
	Material: "bg-blue-100 text-blue-700",
	Tool: "bg-orange-100 text-orange-700",
	Consumable: "bg-gray-100 text-gray-600",
};

function update(field: keyof Supply, value: unknown): void {
	emit("update", { ...props.supply, [field]: value });
}

function cycleType(): void {
	const types: Supply["supply_type"][] = ["Material", "Tool", "Consumable"];
	const idx = types.indexOf(props.supply.supply_type);
	update("supply_type", types[(idx + 1) % types.length]);
}
</script>

<template>
	<div class="flex items-start gap-2 py-1.5 group/row">
		<!-- type chip -->
		<button
			v-if="!readonly"
			type="button"
			:class="['text-xs font-medium rounded px-2 py-1 shrink-0 whitespace-nowrap', typeColors[supply.supply_type ?? 'Material']]"
			@click="cycleType"
		>
			{{ supply.supply_type || "Material" }}
		</button>
		<span
			v-else
			:class="['text-xs font-medium rounded px-2 py-1 shrink-0', typeColors[supply.supply_type ?? 'Material']]"
		>
			{{ supply.supply_type || "Material" }}
		</span>

		<!-- item name -->
		<input
			v-if="!readonly"
			type="text"
			:value="supply.item_name"
			:placeholder="__('Item name')"
			class="flex-1 min-w-0 text-sm border border-gray-200 rounded px-2 py-1 focus:outline-none focus:ring-1 focus:ring-blue-400"
			@input="update('item_name', ($event.target as HTMLInputElement).value)"
		/>
		<span v-else class="flex-1 min-w-0 text-sm">{{ supply.item_name }}</span>

		<!-- qty -->
		<input
			v-if="!readonly"
			type="number"
			:value="supply.quantity"
			min="0"
			:placeholder="__('Qty')"
			class="w-16 text-sm border border-gray-200 rounded px-2 py-1 focus:outline-none focus:ring-1 focus:ring-blue-400"
			@input="update('quantity', parseFloat(($event.target as HTMLInputElement).value) || 0)"
		/>
		<span v-else-if="supply.quantity" class="text-sm text-gray-600 shrink-0">
			{{ supply.quantity }}
		</span>

		<!-- unit -->
		<span v-if="supply.unit" class="text-sm text-gray-500 shrink-0">{{ supply.unit }}</span>

		<!-- optional badge -->
		<span
			v-if="supply.optional"
			class="text-xs text-gray-400 shrink-0 italic"
		>{{ __("optional") }}</span>

		<!-- remove -->
		<button
			v-if="!readonly"
			type="button"
			class="opacity-0 group-hover/row:opacity-100 text-gray-400 hover:text-red-500 transition-opacity shrink-0"
			@click="emit('remove')"
		>
			<LucideX class="w-4 h-4" />
		</button>
	</div>
</template>
