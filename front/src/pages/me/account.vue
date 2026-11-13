<script setup lang="ts">
import BCustomerDetailsForm from "@/components/BCustomerDetailsForm.vue";
import BMyBadges from "@/components/BMyBadges.vue";
import BPaymentMethods from "@/components/BPaymentMethods.vue";
import BUserDetailsForm from "@/components/BUserDetailsForm.vue";
import BUserProfilePictureForm from "@/components/BUserProfilePictureForm.vue";
import { hasPermission } from "@/composables/usePermissions";
import { getSessionUserInfo } from "@/composables/session";
import { BButton, BHeader, BHeader2, BLayout, BLayoutPage } from "@/dokos-ui";
import { computed } from "vue";

const userInfo = getSessionUserInfo();
const showBadgesSection = computed(() => !!userInfo?.data?.has_active_badge_types);
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader :title="__('My account')" />
      <main>
        <BUserProfilePictureForm />
        <BUserDetailsForm>
          <template #actions>
            <BButton
              theme="blue"
              variant="soft"
              leading-icon="lock"
              href="/update-password"
            >
              {{ __("Change my password…") }}
            </BButton>
            <BButton
              theme="red"
              variant="soft"
              leading-icon="user-x"
              href="/request-for-account-deletion"
            >
              {{ __("Delete my account…") }}
            </BButton>
          </template>
        </BUserDetailsForm>
        <br />
        <br />
        <BCustomerDetailsForm v-if="hasPermission('p_read_all_invoices')" />
        <template v-if="showBadgesSection">
          <br />
          <br />
          <BHeader2> {{ __("My badges") }} </BHeader2>
          <BMyBadges />
        </template>
        <br />
        <br />
        <BHeader2> {{ __("Payment methods") }} </BHeader2>
        <BPaymentMethods />
      </main>
    </BLayoutPage>
  </BLayout>
</template>
