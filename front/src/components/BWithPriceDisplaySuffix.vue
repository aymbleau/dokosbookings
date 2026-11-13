<script setup lang="ts">
import { useCartSettings } from '@/composables/settings';

const cartSettings = useCartSettings()

const tr = (x: string) => {
	if (x == "Excl. Tax") {
		return __("excl. tax")
	} else if (x == "Incl. Tax") {
		return __("incl. tax")
	}
	return x
}
</script>

<template>
	<template v-if="cartSettings?.price_display_suffix == 'Custom'">
		<slot />
		<span class="price-display-suffix">&nbsp;{{ tr(cartSettings.custom_price_display_suffix) }}</span>
	</template>
	<template v-else-if="cartSettings?.price_display_suffix">
		<slot />
		<span class="price-display-suffix">&nbsp;{{ tr(cartSettings.price_display_suffix) }}</span>
	</template>
	<template v-else>
		<slot />
	</template>
</template>

<style>
.price-display-suffix {
	@apply text-xs font-medium tracking-tight;
}
</style>
