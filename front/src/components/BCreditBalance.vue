<script setup lang="ts">
import { useCreditBalanceRes, useCreditTypesRes } from "@/composables/credits";
import { computed } from "vue";

const res = useCreditBalanceRes();
const creditTypesRes = useCreditTypesRes();
const empty = computed(() => res.data && !res.loading && Object.keys(res.data).length === 0)
</script>

<template>
  <div class="flex flex-wrap" v-if="res.data && creditTypesRes.data">
    <div class="rounded border-2 py-2 px-3" v-for="(value, key) in res.data">
      <span class="font-extrabold opacity-75">
        {{ value }}
      </span>
      <span> &times; </span>
      <span class="font-medium">
        {{ creditTypesRes.data[key]?.label ?? key }}
      </span>
    </div>
  </div>
  <div v-if="empty">
    Votre solde de crédits est à zéro
  </div>
  <div v-else-if="res.loading">
    Chargement…
  </div>
</template>
