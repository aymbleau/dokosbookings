<script setup lang="ts">
import BCustomerDetailsForm from "@/components/BCustomerDetailsForm.vue";
import BMyBadges from "@/components/BMyBadges.vue";
import BPaymentMethods from "@/components/BPaymentMethods.vue";
import BUserDetailsForm from "@/components/BUserDetailsForm.vue";
import BUserProfilePictureForm from "@/components/BUserProfilePictureForm.vue";
import { hasPermission } from "@/composables/usePermissions";
import { BButton, BHeader, BHeader2, BLayout, BLayoutPage } from "@/dokos-ui";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Mon compte" />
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
              Changer mon mot de passe…
            </BButton>
            <BButton
              theme="red"
              variant="soft"
              leading-icon="user-x"
              href="/request-for-account-deletion"
            >
              Supprimer mon compte…
            </BButton>
          </template>
        </BUserDetailsForm>
        <br />
        <br />
        <BCustomerDetailsForm v-if="hasPermission('p_read_all_invoices')" />
        <br />
        <br />
        <BHeader2> Mes badges </BHeader2>
        <BMyBadges />
        <br />
        <br />
        <BHeader2> Moyens de paiement </BHeader2>
        <BPaymentMethods />
      </main>
    </BLayoutPage>
  </BLayout>
</template>
