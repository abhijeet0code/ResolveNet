import React from "react";
import ProfileSetupWizard from "./ProfileSetupWizard ";

// The step-by-step wizard is reserved for first-time profile creation.
// Existing users edit their details through the separate Edit Profile page.
const ProfileSetup = () => <ProfileSetupWizard />;

export default ProfileSetup;
