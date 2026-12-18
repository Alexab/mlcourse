"""Check each control in isolation at both endpoints and every categorical choice."""
import json
import warnings
from mlcourse.courseware import UNITS,model


def check():
    count=0
    errors=[]
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        for k in UNITS:
            m=model(k)
            for name,a in m.controls.items():
                values=range(len(a[2])) if len(a)==3 else a[2:4]
                for x in values:
                    state=m.create({name:x},seed=47)
                    frames=[state] if m.sweep else [state,m.apply(state,{'t':m.steps})]
                    for step in frames:
                        try:
                            result=m.evaluate(step)
                            json.dumps(result,allow_nan=False)
                            assert result['metrics'] and result['formula']
                            assert result['state']['params'][name]==x
                            assert result['state']['t']<=result.get('stepLimit',m.steps)
                        except Exception as error:
                            errors.append((k,name,x,step['t'],repr(error)))
                        count+=1
    print(len(UNITS),'scenes,',count,'edge checks,',len(errors),'errors')
    assert not errors,errors[:10]


if __name__=='__main__':check()
