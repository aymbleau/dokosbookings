<script setup lang="ts">
import BLayoutBasicGrid from "@/components/BLayoutBasicGrid.vue";

import { useCreditTypesRes } from "@/composables/credits";
import { computed } from "vue";
import BButton from "./BButton.vue";
import BCreditTypeCard from "./BCreditTypeCard.vue";

const props = defineProps<{
  limit?: number;
}>();

const res = useCreditTypesRes();

const creditTypes = computed(() => (res.data ? Object.values(res.data) : []));
const creditTypesLimited = computed(() => {
  if (props.limit) {
    return creditTypes.value.slice(0, props.limit);
  } else {
    return creditTypes.value;
  }
});
</script>

<template>
  <BLayoutBasicGrid>
    <template v-for="creditType in creditTypesLimited">
      <BCreditTypeCard :credit-type="creditType" />
    </template>

    <BButton
      v-if="creditTypes.length > props.limit"
      class="place-self-center"
      theme="primary"
      trailing-icon="arrow-right"
    >
      Voir tous les crédits
    </BButton>
  </BLayoutBasicGrid>
</template>
