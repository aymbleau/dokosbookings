<script setup lang="ts">
import { useCreditBalanceRes, useCreditTypesRes } from "@/composables/credits";

const res = useCreditBalanceRes();
const creditTypesRes = useCreditTypesRes();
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
</template>
