<script setup lang="ts">
import BButton from "@/components/BButton.vue";
import BCustomerDetailsForm from "@/components/BCustomerDetailsForm.vue";
import BHeader from "@/components/BHeader.vue";
import BHeader1 from "@/components/BHeader1.vue";
import BHeaderActions from "@/components/BHeaderActions.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
import BPaymentMethods from "@/components/BPaymentMethods.vue";
import BUserDetailsForm from "@/components/BUserDetailsForm.vue";
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Mon compte" />
      <main>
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
        <BCustomerDetailsForm />
        <br />
        <br />
        <BHeader2>
          Moyens de paiement
        </BHeader2>
        <BPaymentMethods />
      </main>
    </BLayoutPage>
  </BLayout>
</template>
