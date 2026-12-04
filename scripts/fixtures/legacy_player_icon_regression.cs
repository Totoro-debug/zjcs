using System;
using System.Collections;

namespace Zjcs.Editor
{
    public static partial class OfficialMap12PlayModeAcceptance
    {
        public static IEnumerator VerifyCurrentIconRegression()=>VerifyTeamIconSteps();
        static void SteleRequire(bool value,string reason)
        {if(!value)throw new InvalidOperationException("Shared team icon regression: "+reason);}
    }
}
