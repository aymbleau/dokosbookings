<script setup lang="ts">
import { booking_resource_contract_t } from "@/types";

const props = defineProps<{
  contractType: booking_resource_contract_t;
}>();
</script>

<template>
  <BButton
    theme="white"
    variant="outline"
    class="relative h-10"
    :href="'/' + contractType.website_item_route"
  >
    <template #body>
      <div class="h-full gap-2 flex items-center truncate">
        <BRichIcon name="Date Range" class="size-6" />
        <div class="mr-auto font-semibold truncate">
          {{ contractType.label }}
        </div>
        <BChevron title="Click to select this contract" />
      </div>
    </template>
  </BButton>
</template>
