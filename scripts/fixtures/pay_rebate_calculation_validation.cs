using System;
using System.Collections.Generic;
using Zjcs.Official.PayRebate;

public static class PayRebateCalculationValidation
{
    public static int Run(TopUpRebateSetting[] settings)
    {
        int checks = 0;
        Action<bool,string> require = (ok, message) => { if (!ok) throw new Exception(message); checks++; };
        Func<long,int> cny = amount => TopUpRebateCalculator.GetCurrentVoucher(amount, ECurrencyType.CNY, settings);
        long[] inputs = { -1, 0, 1, 2, 799, 800, 801, 3599, 3600, 3601, 4000 };
        int[] expected = { 0, 0, 2, 3, 1199, 1200, 1202, 4559, 4560, 4562, 4980 };
        for (int i = 0; i < inputs.Length; i++) require(cny(inputs[i]) == expected[i], "Native CNY tier boundary: " + inputs[i]);
        require(cny(802) - cny(801) == 1, "Incremental entitlement uses the cumulative rounded total, including an earlier fractional rounding credit");
        require(cny(20) == 30 && 20 * cny(1) == 40, "Separate order rounding would overgrant vouchers");
        require(TopUpRebateCalculator.GetCurrentVoucherFormulaString(0, ECurrencyType.CNY, settings) == "(0 * 150%) = 0", "Original zero formula");
        require(TopUpRebateCalculator.GetCurrentVoucherFormulaString(4000, ECurrencyType.CNY, settings) == "(800 * 150%) + (2800 * 120%) + (400 * 105%) = 4980", "Original native full tier formula and order");
        require(cny(712700) == 749116, "Preserve the original single-precision intermediate rounding at larger cumulative totals");
        long[][] boundaries = {
            new long[] { 1, 9999, 14999 }, new long[] { 1, 10000, 15000 }, new long[] { 1, 10001, 15002 },
            new long[] { 1, 50000, 63000 }, new long[] { 1, 50001, 63002 },
            new long[] { 2, 15779, 23669 }, new long[] { 2, 15780, 23670 }, new long[] { 2, 15781, 23672 },
            new long[] { 2, 78900, 99414 }, new long[] { 2, 78901, 99416 },
            new long[] { 3, 150000, 225000 }, new long[] { 3, 150001, 225002 },
            new long[] { 3, 750000, 945000 }, new long[] { 3, 750001, 945002 }
        };
        foreach (var row in boundaries) require(TopUpRebateCalculator.GetCurrentVoucher(row[1], (ECurrencyType)row[0], settings) == row[2], "Original currency tier threshold: " + row[0] + "/" + row[1]);
        var random = new Random(911156995);
        foreach (ECurrencyType currency in Enum.GetValues(typeof(ECurrencyType)))
        {
            // Integral tier allocations are an exact independent decimal oracle;
            // fractional native float rounding is covered by explicit boundary cases.
            for (int sample = 0; sample < 2500; sample++)
            {
                long amount = random.Next(0, 1001) * 100L;
                decimal total = 0;
                for (int tier = 0; tier < settings.Length; tier++)
                {
                    long lower = settings[tier].MinStarValue[currency];
                    long upper = tier + 1 < settings.Length ? settings[tier + 1].MinStarValue[currency] : amount;
                    long allocation = Math.Max(0L, Math.Min(amount, upper) - lower);
                    total += allocation * (decimal)settings[tier].VoucherPercent / 100m;
                }
                int value = TopUpRebateCalculator.GetCurrentVoucher(amount, currency, settings);
                require(value == (int)Math.Ceiling(total), "Independent cumulative tier allocation: " + currency + "/" + amount);
                if (sample < 4) require(TopUpRebateCalculator.GetCurrentVoucherFormulaString(amount, currency, settings).EndsWith("= " + value), "Native formula agrees with the displayed cumulative award");
            }
        }
        return checks;
    }
    public static int RunAwards(TopUpRebateSetting[] settings,int voucherItemId,IReadOnlyDictionary<int,int> appearances)
    {
        int checks=0;
        Action<bool,string> require=(ok,message)=>{if(!ok)throw new Exception(message);checks++;};
        require(voucherItemId==16&&appearances.Count==2&&appearances[0]==36000&&appearances[1]==36100,"Selected native voucher and both-sex appearance identities");
        require(!TopUpRebateCalculator.TryGetPayRebateAward(0,ECurrencyType.CNY,settings,voucherItemId,appearances,out var empty)&&empty==null,"Zero cash has no native cumulative award");
        require(!TopUpRebateCalculator.TryGetPayRebateAward(-1,ECurrencyType.CNY,settings,voucherItemId,appearances,out empty)&&empty==null,"Negative cash has no native cumulative award");
        foreach(ECurrencyType currency in Enum.GetValues(typeof(ECurrencyType)))
        {
            int threshold=settings[settings.Length-1].MinStarValue[currency];
            require(TopUpRebateCalculator.TryGetPayRebateAward(threshold-1,currency,settings,voucherItemId,appearances,out var below)
                &&below.Count==1&&below[voucherItemId]==TopUpRebateCalculator.GetCurrentVoucher(threshold-1,currency,settings),"Below the native threshold awards vouchers only: "+currency);
            foreach(long amount in new long[]{threshold,threshold+1L,threshold*10L})
                require(TopUpRebateCalculator.TryGetPayRebateAward(amount,currency,settings,voucherItemId,appearances,out var eligible)
                    &&eligible.Count==3&&eligible[36000]==1&&eligible[36100]==1
                    &&eligible[voucherItemId]==TopUpRebateCalculator.GetCurrentVoucher(amount,currency,settings),"Native cumulative appearance awards are one of each sex at and above threshold: "+currency+"/"+amount);
        }
        require(!TopUpRebateCalculator.TryGetPayRebateAward(1,(ECurrencyType)99,settings,voucherItemId,appearances,out var unsupported)
            &&unsupported.Count==0,"Unsupported currencies cannot generate a partial native award");
        return checks;
    }
}
