import React from "react";
import ProfileSetupWizard from "./ProfileSetupWizard ";

// Shared profile setup/edit entry point.
// The wizard keeps normal profile editing available and conditionally
// collects government verification details when that occupation is selected.
const ProfileSetup = () => <ProfileSetupWizard isEdit />;

export default ProfileSetup;
