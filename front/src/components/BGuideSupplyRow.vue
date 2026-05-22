<script setup lang="ts">
import { computed } from "vue";
import { FileUploader } from "frappe-ui";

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
	file?: string;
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
	<div class="flex items-center gap-2 py-1.5 group/row flex-wrap">
		<!-- type chip -->
		<button
			v-if="!readonly"
			type="button"
			:class="['text-xs font-medium rounded px-2 py-1 shrink-0 whitespace-nowrap', typeColors[supply.supply_type ?? 'Material']]"
			@click="cycleType"
		>
			{{ __(supply.supply_type || "Material") }}
		</button>
		<span
			v-else
			:class="['text-xs font-medium rounded px-2 py-1 shrink-0', typeColors[supply.supply_type ?? 'Material']]"
		>
			{{ __(supply.supply_type || "Material") }}
		</span>

		<!-- item name -->
		<input
			v-if="!readonly"
			type="text"
			:value="supply.item_name"
			:placeholder="__('Item name')"
			class="flex-1 min-w-[120px] text-sm border border-gray-200 rounded px-2 py-1 focus:outline-none focus:ring-1 focus:ring-blue-400"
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

		<!-- file upload -->
		<div v-if="!readonly" class="shrink-0">
			<FileUploader
				v-if="!supply.file"
				@success="(v: any) => update('file', v.file_url)"
			>
				<template #default="{ openFileSelector }">
					<button
						type="button"
						class="text-gray-400 hover:text-blue-500 transition-colors"
						@click="openFileSelector"
						:title="__('Attach file')"
					>
						<LucidePaperclip class="w-4 h-4" />
					</button>
				</template>
			</FileUploader>
			<div v-else class="flex items-center gap-1 bg-gray-100 rounded px-2 py-0.5 max-w-[120px]">
				<LucideFile class="w-3 h-3 text-gray-500 shrink-0" />
				<a :href="supply.file" target="_blank" class="text-xs text-blue-600 truncate hover:underline flex-1">
					{{ supply.file.split('/').pop() }}
				</a>
				<button
					type="button"
					class="text-gray-400 hover:text-red-500 shrink-0"
					@click="update('file', '')"
				>
					<LucideX class="w-3 h-3" />
				</button>
			</div>
		</div>
		<div v-else-if="supply.file" class="shrink-0 flex items-center gap-1">
			<LucideFile class="w-3 h-3 text-gray-500" />
			<a :href="supply.file" target="_blank" class="text-xs text-blue-600 hover:underline">
				{{ __("File") }}
			</a>
		</div>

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
