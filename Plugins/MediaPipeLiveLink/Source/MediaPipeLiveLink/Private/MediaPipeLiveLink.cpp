#include "MediaPipeLiveLink.h"
#include "MediaPipeLiveLinkSource.h"
#include "Features/IModularFeatures.h"
#include "ILiveLinkClient.h"
#include "LiveLinkClientReference.h"
#include "Misc/CoreDelegates.h"

DEFINE_LOG_CATEGORY_STATIC(LogMediaPipeLiveLink, Log, All);

#define LOCTEXT_NAMESPACE "FMediaPipeLiveLinkModule"

void FMediaPipeLiveLinkModule::StartupModule()
{
    PostEngineInitHandle = FCoreDelegates::GetOnPostEngineInit().AddRaw(this, &FMediaPipeLiveLinkModule::AddDefaultSource);
}

void FMediaPipeLiveLinkModule::ShutdownModule()
{
    FCoreDelegates::GetOnPostEngineInit().Remove(PostEngineInitHandle);
}

void FMediaPipeLiveLinkModule::AddDefaultSource()
{
    // Diagnostic: more than 1 means another module registered under "LiveLinkClient".
    UE_LOG(LogMediaPipeLiveLink, Log, TEXT("LiveLinkClient modular feature implementations: %d"),
        IModularFeatures::Get().GetModularFeatureImplementationCount(ILiveLinkClient::ModularFeatureName));

    // Ask the LiveLink module for its own client instead of taking whatever
    // is registered first under the modular feature name.
    ILiveLinkClient* Client = FLiveLinkClientReference().GetClient();
    if (!Client)
    {
        UE_LOG(LogMediaPipeLiveLink, Warning, TEXT("No Live Link client yet, default source not added."));
        return;
    }

    const FString OurType(FMediaPipeLiveLinkSource::SourceTypeName);
    for (const FGuid& SourceGuid : Client->GetSources())
    {
        if (Client->GetSourceType(SourceGuid).ToString() == OurType) return;
    }

    Client->AddSource(MakeShared<FMediaPipeLiveLinkSource>(FMediaPipeLiveLinkSettings()));
}

#undef LOCTEXT_NAMESPACE

IMPLEMENT_MODULE(FMediaPipeLiveLinkModule, MediaPipeLiveLink)
